import { useCallback, useEffect, useState } from "react";
import {
  PROVINCES,
  NATIONAL_BASIS,
  FALLBACK_DOCS,
  mockToUnits,
  unitKind,
  provinceByCode,
  fold,
} from "./data.js";

export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "/api/v1";

const LOOKUP_API = import.meta.env.VITE_LOOKUP_API !== "false";

const KIND = {
  phuong: "Phường",
  xa: "Xã",
  thi_tran: "Thị trấn",
  dac_khu: "Đặc khu",
  huyen: "Huyện",
  quan: "Quận",
  thi_xa: "Thị xã",
  thanh_pho: "Thành phố",
};
function kindLabel(type, name) {
  return (
    KIND[String(type || "").toLowerCase()] ||
    (/^[A-ZÀ-Ỹ]/.test(type || "") ? type : unitKind(name))
  );
}

function normalizeApiUnit(u, provinceCode, i) {
  const newName = u.new_unit_name || u.new_name || "";
  return {
    id: `${provinceCode}_${i}`,
    province: provinceCode,
    newName,
    newType: kindLabel(u.new_unit_type, newName),
    oldUnits: (u.old_units || []).map((o) => {
      const name = o.name || o.old_unit_name || "";
      const parent = o.parent_name || o.old_parent || "";
      return {
        key:
          o.id != null
            ? `id:${o.id}`
            : `${fold(name)}|${fold(parent)}|${fold(o.province_old || provinceCode)}`,
        name,
        type: kindLabel(o.type, name),
        parent,
        provinceOld: o.province_old || "",
        merge: o.merge_type || "unknown",
      };
    }),
    hq: u.headquarters_address || "",
    decisionNumber: u.decision_number || "",
    decisionDate: u.decision_date || "",
    sourceUrl: /^https?:\/\//.test(u.source_url || "") ? u.source_url : "",
    sample: false,
  };
}

function isRealDoc(d) {
  const code = String(d?.doc_code || "").trim();
  return (
    /^\d+\/(\d{4}\/)?[A-ZĐ]/.test(code) &&
    !/tổng hợp tự động/i.test(d?.title || "")
  );
}

function docScope(title) {
  const m = String(title || "").match(
    /(?:của|tại)\s+((?:tỉnh|thành phố|TP\.?)\s+[^,;()]+?)(?:\s+năm\s+\d{4})?\s*$/i,
  );
  return m ? m[1].trim() : "";
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function getJson(path) {
  const r = await fetch(`${API_BASE_URL}${path}`, {
    signal: AbortSignal.timeout(5_000),
  });
  const body = await r.json();
  if (!body || body.success !== true) throw new Error("bad response");
  return body.data;
}

async function getJsonRetry(path, tries = 2) {
  try {
    return await getJson(path);
  } catch (e) {
    if (tries <= 1) throw e;
    await sleep(700);
    return getJsonRetry(path, tries - 1);
  }
}

export function buildBasis(units) {
  const tally = {};
  for (const u of units) {
    if (!u.decisionNumber || u.sample) continue;
    const t = (tally[u.province] ||= {});
    const e = (t[u.decisionNumber] ||= {
      code: u.decisionNumber,
      url: "",
      date: "",
      n: 0,
    });
    e.n += 1;
    if (!e.url && u.sourceUrl) e.url = u.sourceUrl;
    if (!e.date && u.decisionDate) e.date = u.decisionDate;
  }
  const out = {};
  for (const [prov, t] of Object.entries(tally)) {
    out[prov] = Object.values(t).sort((a, b) => b.n - a.n)[0];
  }
  return out;
}

async function loadDirectory() {
  if (!LOOKUP_API) {
    const sample = mockToUnits();
    return {
      units: sample,
      docs: FALLBACK_DOCS,
      live: false,
      failed: [],
      basis: buildBasis(sample),
    };
  }

  const list = PROVINCES.filter((p) => p.apiCode);
  const results = await Promise.allSettled(
    list.map(async (p) => {
      const data = await getJsonRetry(
        `/units?province_code=${encodeURIComponent(p.apiCode)}`,
      );
      return (data.units || []).map((u, i) => normalizeApiUnit(u, p.code, i));
    }),
  );
  let units = [];
  const failed = [];
  results.forEach((r, idx) => {
    if (r.status === "fulfilled" && r.value.length) {
      units = units.concat(r.value);
    } else {
      failed.push(list[idx].code);
    }
  });

  let docs = [];
  try {
    const d = await getJsonRetry("/legal-documents");
    if (Array.isArray(d)) {
      docs = d.filter(isRealDoc).map((x) => ({
        code: x.doc_code,
        title: x.title,
        date: x.issue_date,
        url: /^https?:\/\//.test(x.source_url || "") ? x.source_url : "",
        scope: docScope(x.title),
      }));
    }
  } catch {
    // Keep the document list empty when the API is unavailable.
  }
  return {
    units,
    docs,
    live: units.length > 0,
    failed,
    basis: buildBasis(units),
  };
}
export function useDirectory() {
  const [tick, setTick] = useState(0);
  const [state, setState] = useState({
    units: [],
    docs: [],
    live: false,
    failed: [],
    basis: {},
    loading: true,
  });
  const reload = useCallback(() => {
    setState((s) => ({ ...s, loading: true }));
    setTick((n) => n + 1);
  }, []);
  useEffect(() => {
    let cancelled = false;
    loadDirectory()
      .then((d) => {
        if (!cancelled) setState({ ...d, loading: false });
      })
      .catch(() => {
        if (!cancelled)
          setState({
            units: [],
            docs: [],
            live: false,
            failed: PROVINCES.map((p) => p.code),
            basis: {},
            loading: false,
          });
      });
    return () => {
      cancelled = true;
    };
  }, [tick]);
  return { ...state, reload };
}

export function buildStats(units, docs) {
  const perProvince = {};
  const oldSeen = {};
  const allOld = new Set();
  for (const p of PROVINCES) {
    perProvince[p.code] = { newUnits: 0, oldUnits: 0, partial: 0 };
    oldSeen[p.code] = new Set();
  }
  for (const u of units) {
    const s = perProvince[u.province];
    if (!s) continue;
    s.newUnits += 1;
    for (const o of u.oldUnits) {
      const key =
        o.key ||
        `${fold(o.name)}|${fold(o.parent)}|${fold(o.provinceOld || u.province)}`;
      oldSeen[u.province].add(key);
      allOld.add(key);
    }
    s.partial += u.oldUnits.some((o) => o.merge === "mot_phan") ? 1 : 0;
  }
  for (const p of PROVINCES)
    perProvince[p.code].oldUnits = oldSeen[p.code].size;

  const oldProvinces = PROVINCES.reduce(
    (n, p) => n + p.merged.split(",").length,
    0,
  );
  const newUnits = Object.values(perProvince).reduce(
    (n, s) => n + s.newUnits,
    0,
  );
  const docCodes = new Set([NATIONAL_BASIS.code, ...docs.map((d) => d.code)]);
  return {
    provinces: PROVINCES.length,
    oldProvinces,
    oldUnits: allOld.size,
    mappings: units.reduce((n, u) => n + u.oldUnits.length, 0),
    newUnits,
    docs: docCodes.size,
    perProvince,
  };
}

export { provinceByCode };
