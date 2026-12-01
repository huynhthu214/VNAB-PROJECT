// No connections to PostgreSQL, embedding models or providers.
const assert = require("node:assert/strict");
const test = require("node:test");
const path = require("node:path");
const {createRequire} = require("node:module");
const {MODEL, meter} = require("./e3_cohere_meter.cjs");

const backend = createRequire(path.resolve(__dirname, "../../backend/package.json"));

test("native Cohere SDK transport is counted once and quota errors fail closed", async () => {
  const {CohereClientV2} = backend("cohere-ai");
  let calls = 0;
  const events = [];
  const scope = {method:"naive_rag", attempts:0};
  const guard = meter({limit:2, remaining:2, minIntervalMs:0, append:x=>events.push(x),
    fetch:async () => {
      calls++;
      return new Response('{"message":"quota"}', {status:429, headers:{"Content-Type":"application/json"}});
    }});
  const sdk = new CohereClientV2({token:"fixture", fetch:(input, opts)=>guard.countedFetch(scope,input,opts)});
  await assert.rejects(sdk.chat({model:MODEL,messages:[{role:"user",content:"fixture"}]},{maxRetries:0}));
  await assert.rejects(guard.countedFetch({method:"modular_rag",attempts:0},
                         "https://api.cohere.com/v2/chat", {method:"POST"}));
  assert.equal(calls,1);
  assert.equal(guard.state().halted,true);
  assert.deepEqual(events.map(x=>x.event),["attempt","result"]);
  assert.equal(events[1].status,429);
  assert.throws(()=>meter({limit:3,remaining:2}));
});

test("actual M2/M4 controller uses original embedding bytes; M4 SQL hit skips embedding", async () => {
  const embeddingCalls = [], llmCalls = [], sqlParams = [];
  let structuredHit = false;
  const chunk = {id:1,content:"fixture context",section_label:"Điều 1",doc_code:"fixture",
                 title:"fixture",source_url:"",similarity:.9};
  const oldRow = {old_id:1,old_name:"Xã Mẫu",new_name:"Xã Mới",name_norm:"xa mau",parent_name:"Huyện Mẫu",
                  province_old:"Tỉnh Mẫu",new_province_name:"Tỉnh Mới",province_new_id:1,
                  merge_type:"toan_bo",doc_code:"fixture",doc_title:"fixture"};
  const mock = (name,exports) => {
    const id = backend.resolve(name);
    require.cache[id] = {id,filename:id,loaded:true,exports};
  };
  mock("./src/config/db.js",{query:async (sql, params=[]) => {
    sqlParams.push(params);
    if (sql.includes("INSERT INTO qa_logs")) return {rows:[{id:1}]};
    if (sql.includes("FROM admin_units_old o") && sql.includes("ORDER BY length(o.name)") && structuredHit)
      return {rows:[oldRow]};
    if (sql.includes("FROM document_chunks")) return {rows:[chunk]};
    return {rows:[]};
  }});
  mock("axios",{post:async (url,payload) => {
    assert.equal(url,"http://localhost:8001/embed");
    embeddingCalls.push(payload.text);
    return {data:{embedding:[1]}};
  }});
  mock("./src/utils/lookupNormalize.js",{canonicalizeQuestion:async (_db,q)=>q+" SQL_ONLY"});
  mock("./src/services/llmProviders.js",{
    PROVIDERS:{cohere:true}, callLLM:async (_p,_sys,q)=>{llmCalls.push(q); return {text:"fixture answer"};},
    isConnectionError:()=>false, RateLimitError:class extends Error {}, ServiceUnavailableError:class extends Error {}
  });
  process.env.DEBUG_PROMPT_LOG="0";
  process.env.LOOKUP_NORMALIZE="modular_rag";
  const {ask}=backend("./src/controllers/qa.controller.js");
  const text="  xa mau, o dau  ";
  async function invoke(model) {
    const res={status(code){this.code=code;return this;},json(value){this.value=value;return this;}};
    await ask({body:{question:text,model,llm_provider:"cohere"}},res);
    assert.equal(res.code,200);
    return res.value.data.answer_type;
  }
  assert.equal(await invoke("naive_rag"),"rag_generated");
  assert.equal(await invoke("modular_rag"),"rag_generated");
  assert.deepEqual(embeddingCalls,[text,text]);
  assert.deepEqual(llmCalls,[text,text]);
  assert(sqlParams.flat().includes(text+" SQL_ONLY"));
  structuredHit=true;
  assert.equal(await invoke("modular_rag"),"structured_lookup");
  assert.equal(embeddingCalls.length,2);
  assert.equal(llmCalls.length,2);
});
