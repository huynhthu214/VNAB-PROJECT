const { GoogleGenerativeAI } = require("@google/generative-ai");
const { CohereClientV2 } = require("cohere-ai");
const telemetry = require("./e3Telemetry");

const genAI = new GoogleGenerativeAI(process.env.GEMINI_API_KEY);
const cohere = new CohereClientV2({ token: process.env.COHERE_API_KEY });

class ServiceUnavailableError extends Error {
  constructor(message) {
    super(message);
    this.name = "ServiceUnavailableError";
  }
}

class RateLimitError extends Error {
  constructor(message, retryAfterMs = null) {
    super(message);
    this.name = "RateLimitError";
    this.retryAfterMs = retryAfterMs;
  }
}

function isConnectionError(err) {
  const causeCode = err.cause?.code;
  return (
    err.code === "ECONNREFUSED" ||
    err.code === "ETIMEDOUT" ||
    err.code === "ECONNABORTED" || // axios timeout
    err.status >= 500 ||
    err.response?.status >= 500 ||
    err.message === "fetch failed" ||
    (err.message && err.message.includes("timeout")) || // "timeout of Nms exceeded"
    causeCode === "ECONNREFUSED" ||
    causeCode === "ETIMEDOUT" ||
    causeCode === "ENOTFOUND"
  );
}

function isRateLimitError(err) {
  return err.status === 429 || err.response?.status === 429;
}

function isMonthlyQuotaError(err) {
  const msg = err.body?.message || err.message || "";
  return /calls\s*\/\s*month/i.test(msg);
}

async function callGemini(systemPrompt, question, attempt = 0, retryWaitMsSoFar = 0) {
  const model = genAI.getGenerativeModel({
    model: "gemini-3.5-flash-lite",
    systemInstruction: systemPrompt,
    generationConfig: {
      thinkingConfig: { thinkingLevel: "medium" }, // suy luận vừa phải, tiết kiệm token/thời gian
    },
  });
  const ticket = telemetry.begin(attempt, retryWaitMsSoFar);
  let usage, version, error, succeeded = false;
  try {
    const result = await model.generateContent(question);
    usage = result.response.usageMetadata;
    version = ticket ? result.response.modelVersion : null;
    const answer = {
      text: result.response.text(),
      input_tokens: usage?.promptTokenCount ?? null,
      output_tokens: usage?.candidatesTokenCount ?? null,
    };
    succeeded = true;
    return answer;
  } catch (err) {
    error = err;
    throw err;
  } finally {
    telemetry.end(ticket, usage, version, error, succeeded);
  }
}

async function callCohere(systemPrompt, question) {
  const response = await cohere.chat({
    model: "command-a-plus-05-2026",
    messages: [
      { role: "system", content: systemPrompt },
      { role: "user", content: question },
    ],
  });
  const textPart = response.message.content.find((c) => c.type === "text");
  if (!textPart) throw new Error("Cohere không trả về nội dung text hợp lệ");

  return {
    text: textPart.text,
    input_tokens: response.usage?.tokens?.inputTokens ?? null,
    output_tokens: response.usage?.tokens?.outputTokens ?? null,
  };
}

const PROVIDERS = {
  gemini: callGemini,
  cohere: callCohere,
};

function getRetryAfterMs(err) {
  const headerVal =
    err.response?.headers?.["retry-after"] ??
    err.response?.headers?.["Retry-After"];
  if (!headerVal) return null;
  const asSeconds = Number(headerVal);
  return Number.isFinite(asSeconds) ? asSeconds * 1000 : null;
}

const MAX_LLM_RETRIES = 2;
const BASE_BACKOFF_MS = 5000;

// 1 request HTTP không được tự ý "treo" quá lâu bên trong để chờ retry.
// Nếu provider (Gemini/Cohere) báo phải chờ hơn mức này, KHÔNG tự sleep()
// trong lúc đang xử lý request của client. Báo lỗi NGAY với đúng retryAfterMs
// thật, để tầng gọi (vd runBatchTest.js, đã có logic chờ đúng retry_after_ms)
// tự quyết định có chờ hay không — việc chờ dài nên xảy ra ở nơi có thể
// log/theo dõi/hủy được, không phải chôn trong 1 request/response.
const MAX_SERVER_SIDE_WAIT_MS = 30000;

async function callLLM(
  providerName,
  systemPrompt,
  question,
  attempt = 0,
  retryWaitMsSoFar = 0,
) {
  const fn = PROVIDERS[providerName];
  if (!fn) throw new Error(`Provider không hợp lệ: ${providerName}`);
  try {
    const result = await fn(systemPrompt, question, attempt, retryWaitMsSoFar);
    return { ...result, retry_wait_ms: retryWaitMsSoFar };
  } catch (err) {
    if (isRateLimitError(err)) {
      const retryAfterMs = getRetryAfterMs(err);

      // Chờ thật quá dài -> báo lỗi ngay, không tự sleep bên trong request
      if (retryAfterMs && retryAfterMs > MAX_SERVER_SIDE_WAIT_MS) {
        throw new RateLimitError(
          `Vượt giới hạn tần suất: ${providerName} (server yêu cầu chờ ${Math.round(retryAfterMs / 1000)}s — dài hơn mức server tự chờ ${MAX_SERVER_SIDE_WAIT_MS / 1000}s, trả lỗi ngay để tầng gọi tự xử lý)`,
          retryAfterMs,
        );
      }

      if (attempt < MAX_LLM_RETRIES) {
        const waitMs = retryAfterMs ?? BASE_BACKOFF_MS * Math.pow(2, attempt);
        await new Promise((r) => setTimeout(r, waitMs));
        return callLLM(
          providerName,
          systemPrompt,
          question,
          attempt + 1,
          retryWaitMsSoFar + waitMs,
        );
      }
      throw new RateLimitError(
        `Vượt giới hạn tần suất: ${providerName}`,
        retryAfterMs,
      );
    }
    // V4 E3-only: retry explicit Gemini 503, sharing the existing 429 retry cap.
    // No additional HTTP retries, no retry for other 5xx or unknown transport failures.
    if (providerName === "gemini" && process.env.E3_TELEMETRY_CONFIG &&
        (err.status ?? err.response?.status) === 503) {
      const hint = getRetryAfterMs(err);
      if (attempt < MAX_LLM_RETRIES && !(hint > MAX_SERVER_SIDE_WAIT_MS)) {
        const waitMs = Math.max(BASE_BACKOFF_MS * Math.pow(2, attempt),
          Number.isFinite(hint) && hint >= 0 ? hint : 0);
        await new Promise((r) => setTimeout(r, waitMs));
        return callLLM(providerName, systemPrompt, question,
          attempt + 1, retryWaitMsSoFar + waitMs);
      }
      throw new ServiceUnavailableError(
        `Không kết nối được LLM provider: ${providerName}`,
      );
    }
    if (isMonthlyQuotaError(err)) {
      throw new RateLimitError(`Hết hạn mức tháng của ${providerName}`, null);
    }
    if (isConnectionError(err))
      throw new ServiceUnavailableError(
        `Không kết nối được LLM provider: ${providerName}`,
      );
    throw err;
  }
}

module.exports = {
  callLLM,
  PROVIDERS,
  ServiceUnavailableError,
  RateLimitError,
  isConnectionError,
};
