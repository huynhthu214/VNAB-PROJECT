/* Read-only restore verification. Run from repository root. No QA calls. */
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const {execFileSync} = require('node:child_process');
const root = process.cwd();
const reportDir = path.join(root,'research','reports','E3');
const tables = ['legal_documents','provinces_old','provinces_new','province_mapping','admin_units_old','admin_units_new','unit_mapping','document_chunks'];
const select = tables.map(t => `SELECT '${t}' AS table_name, count(*) AS row_count, encode(sha256(convert_to(coalesce(string_agg(encode(sha256(convert_to(to_jsonb(t)::text,'UTF8')),'hex'),'' ORDER BY t.id),''),'UTF8')),'hex') AS sha256 FROM public.${t} t`).join(' UNION ALL ');
const query = `SELECT jsonb_build_object('database',current_database(),'server_version',current_setting('server_version'),'extensions',(SELECT jsonb_object_agg(extname,extversion) FROM pg_extension),'tables',(SELECT jsonb_agg(to_jsonb(s) ORDER BY table_name) FROM (${select}) s),'indexes',(SELECT jsonb_agg(to_jsonb(i) ORDER BY tablename,indexname) FROM (SELECT tablename,indexname,indexdef FROM pg_indexes WHERE schemaname='public' AND tablename IN (${tables.map(t=>`'${t}'`).join(',')})) i)) AS evidence`;
const settings = ["SET LOCAL TIME ZONE 'UTC'", "SET LOCAL DateStyle TO 'ISO, YMD'", "SET LOCAL extra_float_digits TO 3"];
const shell = (cmd,args,opts={}) => execFileSync(cmd,args,{encoding:'utf8',...opts}).trim();
const canon = o => Array.isArray(o) ? o.map(canon) : o && typeof o==='object' ? Object.fromEntries(Object.keys(o).sort().map(k=>[k,canon(o[k])])) : o;
const restoreName = 'vnab_e3_restore_check_20261130';
const dest = path.join(reportDir,'E3_database_restore_evidence.json');
const equal = (a,b) => JSON.stringify(canon(a)) === JSON.stringify(canon(b));
function probe(db) {
  const input = ['BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY',...settings,query,'ROLLBACK'].join(';\n')+';\n';
  return JSON.parse(shell('docker',['exec','-i','done_team_db','psql','-X','-qAt','-v','ON_ERROR_STOP=1','-U','postgres','-d',db],{input}));
}
function main() {
  if (fs.existsSync(dest)) throw new Error('Evidence already exists; preserve or rename it before retrying.');
  const referencePath = path.join(reportDir,'E3_runtime_evidence.json');
  const ref = JSON.parse(fs.readFileSync(referencePath,'utf8').replace(/^\uFEFF/,''));
  const live = probe('done_team_db');
  const restored = probe(restoreName);
  const checks = live.tables.map(t=>{
    const r = restored.tables.find(x=>x.table_name===t.table_name);
    const e = ref.docker_db.tables.find(x=>x.table_name===t.table_name);
    return {table_name:t.table_name,live_count:t.row_count,restore_count:r?.row_count??null,live_sha256:t.sha256,restore_sha256:r?.sha256??null,reference_sha256:e?.sha256??null,match:equal(t,r)&&equal(t,e)};
  });
  const restoredLogCount = Number(shell('docker',['exec','done_team_db','psql','-X','-qAt','-v','ON_ERROR_STOP=1','-U','postgres','-d',restoreName,'-c','SELECT count(*) FROM public.qa_logs;']));
  const tableMatch = checks.length===8 && restored.tables.length===8 && ref.docker_db.tables.length===8 && checks.every(t=>t.match);
  const indexesMatch = equal(live.indexes,restored.indexes)&&equal(live.indexes,ref.docker_db.indexes);
  const extensionsMatch = equal(live.extensions,restored.extensions)&&equal(live.extensions,ref.docker_db.extensions);
  const serverVersionMatch = live.server_version===restored.server_version && live.server_version===ref.docker_db.server_version;
  const liveFingerprint = crypto.createHash('sha256').update(JSON.stringify(canon(live.tables))).digest('hex');
  const restoredFingerprint = crypto.createHash('sha256').update(JSON.stringify(canon(restored.tables))).digest('hex');
  const fingerprintMatch = liveFingerprint===restoredFingerprint && liveFingerprint===ref.knowledge_fingerprint_sha256;
  const pass = tableMatch && indexesMatch && extensionsMatch && serverVersionMatch && fingerprintMatch && restoredLogCount===0;
  const out={captured_utc:new Date().toISOString(),status:pass?'PASS':'FAIL',locked:false,reference_file:'E3_runtime_evidence.json',reference_file_sha256:crypto.createHash('sha256').update(fs.readFileSync(referencePath)).digest('hex'),live_db:live.database,restored_db:restored.database,checks,table_match:tableMatch,index_definitions_match:indexesMatch,extensions_match:extensionsMatch,server_version_match:serverVersionMatch,live_fingerprint:liveFingerprint,restored_fingerprint:restoredFingerprint,reference_fingerprint:ref.knowledge_fingerprint_sha256,fingerprint_match:fingerprintMatch,restored_qa_logs_count:restoredLogCount,notes:['Same SQL and canonicalization as collect_e3_fingerprint.cjs.','Index definitions are compared, not physical HNSW graph or query execution plans.','Eight active tables only; backup tables excluded.','No historical dev fingerprint is available.']};
  fs.writeFileSync(dest,JSON.stringify(out,null,2)+'\n',{flag:'wx'});
  for(const t of checks) console.log(t.table_name,t.live_count,t.restore_count,t.match?'MATCH':'MISMATCH');
  console.log('Index definitions:',indexesMatch?'MATCH':'MISMATCH');
  console.log('Extensions:',extensionsMatch?'MATCH':'MISMATCH');
  console.log('Server version:',serverVersionMatch?'MATCH':'MISMATCH');
  console.log('Knowledge fingerprint:',fingerprintMatch?'MATCH':'MISMATCH');
  console.log('Restored qa_logs rows:',restoredLogCount);
  console.log('RESTORE VERIFICATION:',out.status);
  console.log('Evidence:',dest);
  if(!pass)process.exitCode=2;
}
try { main(); } catch(e) { console.error('Restore verification failed:',e.code||e.message); process.exitCode=1; }
