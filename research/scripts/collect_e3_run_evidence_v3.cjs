/* E3 v3 read-only evidence: approved source delta only, no QA or LLM calls. */
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const {execFileSync} = require('node:child_process');
const {createRequire} = require('node:module');
const root = process.cwd();
const reportDir = path.join(root,'research','reports','E3');
const sha = p => crypto.createHash('sha256').update(fs.readFileSync(p)).digest('hex');
const tables = ['legal_documents','provinces_old','provinces_new','province_mapping','admin_units_old','admin_units_new','unit_mapping','document_chunks'];
// UTC and ISO dates, deterministic primary-key ordering, SHA-256 of all row values (including embeddings).
const select = tables.map(t => `SELECT '${t}' AS table_name, count(*) AS row_count, encode(sha256(convert_to(coalesce(string_agg(encode(sha256(convert_to(to_jsonb(t)::text,'UTF8')),'hex'),'' ORDER BY t.id),''),'UTF8')),'hex') AS sha256 FROM public.${t} t`).join(' UNION ALL ');
const query = `SELECT jsonb_build_object('database',current_database(),'server_version',current_setting('server_version'),'extensions',(SELECT jsonb_object_agg(extname,extversion) FROM pg_extension),'tables',(SELECT jsonb_agg(to_jsonb(s) ORDER BY table_name) FROM (${select}) s),'indexes',(SELECT jsonb_agg(to_jsonb(i) ORDER BY tablename,indexname) FROM (SELECT tablename,indexname,indexdef FROM pg_indexes WHERE schemaname='public' AND tablename IN (${tables.map(t=>`'${t}'`).join(',')})) i)) AS evidence`;
const settings = ["SET LOCAL TIME ZONE 'UTC'", "SET LOCAL DateStyle TO 'ISO, YMD'", "SET LOCAL extra_float_digits TO 3"];
const shell = (cmd,args,opts={}) => execFileSync(cmd,args,{encoding:'utf8',...opts}).trim();
const canon = o => Array.isArray(o) ? o.map(canon) : o && typeof o==='object' ? Object.fromEntries(Object.keys(o).sort().map(k=>[k,canon(o[k])])) : o;
let pool;
async function main(){
 if(process.argv.length!==4) throw new Error('Explicit output and lock paths required');
 const lock=JSON.parse(fs.readFileSync(process.argv[3],'utf8').replace(/^\uFEFF/,''));
 const backend = path.join(root,'backend');
 const cfg = JSON.parse(fs.readFileSync(path.join(reportDir,'E3_config_snapshot.json'),'utf8').replace(/^\uFEFF/,''));
 const req = createRequire(path.join(backend,'package.json'));
 // Same config module and .env as the backend; never print DATABASE_URL or secret variables.
 req('dotenv').config({path:path.join(backend,'.env'),quiet:true});
 if (!process.env.DATABASE_URL) throw new Error('DATABASE_URL missing');
 pool = req('./src/config/db.js');
 const client=await pool.connect();
 let backendDB;
 try {
  await client.query('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY');
  for(const s of settings) await client.query(s);
  backendDB=(await client.query(query)).rows[0].evidence;
  await client.query('ROLLBACK');
 } finally {client.release();}
 const dockerDB=JSON.parse(shell('docker',['exec','-i','done_team_db','psql','-X','-qAt','-v','ON_ERROR_STOP=1','-U','postgres','-d','done_team_db'],{input:['BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY',...settings,query,'ROLLBACK'].join(';\n')+';\n'}));
 const matches=JSON.stringify(canon(backendDB))===JSON.stringify(canon(dockerDB));
 const expected={...cfg.source_verification.dev_sha256,...cfg.source_verification.additional_uploaded_hashes_not_in_dev_manifest,'research/scripts/run_e3_dev.py':cfg.source_verification.dev_runner_sha256};
 const historical={...expected};
 expected['backend/src/services/llmProviders.js']=lock.source_hashes['backend/src/services/llmProviders.js'];
 expected['backend/src/services/e3Telemetry.js']=lock.source_hashes['backend/src/services/e3Telemetry.js'];
 if(JSON.stringify(canon({...lock.source_hashes,'research/scripts/run_e3_dev.py':historical['research/scripts/run_e3_dev.py']}))!==JSON.stringify(canon(expected))) throw new Error('Unexpected source delta');
 const sourceHashes={};for(const [f,h] of Object.entries(expected)){const file=path.join(root,f);const actual=fs.existsSync(file)?sha(file):null;sourceHashes[f]={expected:h,actual,match:actual===h};}
 const flagNames=['NORMALIZE_VN','LOOKUP_NORMALIZE','M3_REWRITE','M3_RERANK','M3_CONTEXT_K','M3_SYNTH_ALL','M3_LLM_QUESTION','M3_SAFE_REWRITE','DEBUG_PROMPT_LOG'];
 const flags=Object.fromEntries(flagNames.map(k=>[k,process.env[k]??null]));
 const archive=path.join(reportDir,'database_snapshot.dump');const archiveSha=fs.existsSync(archive)?sha(archive):null;
 const out={captured_utc:new Date().toISOString(),locked:false,git_commit:shell('git',['rev-parse','HEAD']),backend_config_and_docker_fingerprint_match:matches,backend_config_db:backendDB,docker_db:dockerDB,knowledge_fingerprint_sha256:crypto.createHash('sha256').update(JSON.stringify(canon(backendDB.tables))).digest('hex'),source_hashes:sourceHashes,test_runner_sha256:sha(path.join(root,'research/scripts/run_e3_test.py')),archive_sha256:archiveSha,archive_hash_matches_snapshot:archiveSha===cfg.database.archive.sha256_reported,flags_in_probe_process:flags,notes:['Read-only probe using backend configuration, not inspection of a running backend process.','Fingerprint includes all columns of 8 active tables; excludes logs and backup tables.','Archive hash verifies file identity only; no restore performed.','Provider revision and actual server runtime flags remain to be verified separately.']};
 out.historical_source_hashes=historical; out.lock_sha256=sha(path.resolve(process.argv[3])); const dest=path.resolve(process.argv[2]);fs.writeFileSync(dest,JSON.stringify(out,null,2)+'\n',{flag:'wx'});
 console.log('Backend config / Docker fingerprint:',matches?'MATCH':'MISMATCH');
 for(const t of backendDB.tables)console.log(t.table_name,t.row_count,t.sha256);
 console.log('Source hashes:',Object.values(sourceHashes).filter(s=>s.match).length+'/'+Object.keys(sourceHashes).length,'MATCH');
 console.log('Archive checksum:',out.archive_hash_matches_snapshot?'MATCH':'MISMATCH');console.log('Evidence:',dest);
 if(!matches||!out.archive_hash_matches_snapshot||Object.values(sourceHashes).some(s=>!s.match))process.exitCode=2;
}
main().catch(e=>{console.error('Evidence collection failed:',e.code||e.name||'Error','(details suppressed to avoid leaking credentials; check Docker, paths and backend dependencies; existing output is not overwritten)');process.exitCode=1;}).finally(async()=>{if(pool)await pool.end();});
