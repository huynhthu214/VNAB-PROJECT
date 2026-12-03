"""E3 v4 candidate: one isolated Free Tier session, both splits, fail closed.
Offline check is default. Formal execution requires all approvals and frozen evidence.
No gold, no automatic retry/resume. All results and telemetry outside repo.
"""
import argparse, csv, json, os, subprocess, sys, time, zipfile
from datetime import datetime, timezone
from pathlib import Path
import run_e3_test_guarded_v2 as v2
import e3_ledger_v4 as ledger

dev=v2.dev
need=ledger.need
BASE_PROVIDER='c113b0e4f6f8fed6d402467637d3be63f5521ecc9f5b8f4d090030fc51328176'
V2_RUNNER='4340d9faf3b316226547f9ff5ba61d02633b85851613020045d291a778d61f14'
V2_COLLECTOR='738bc4dd9bb7b839760f4cba785d740491b103cf58aebdae201dba7af0037ed6'
STOP='first_terminal_api_logging_telemetry_or_quota_error_v4_free'
PROVIDER='backend/src/services/llmProviders.js'
TELEMETRY='backend/src/services/e3Telemetry.js'
REPORT='research/reports/E3/'
SCRIPT='research/scripts/'
TEMPLATE=REPORT+'E3_execution_lock_template_v4.json'
FIXED=('protocol','demo_method','provider','models','interval_seconds','max_requests_by_split','dataset_sha256','source_hashes','config_sha256','rubric_sha256','runtime_evidence_sha256','restore_evidence_sha256','database_snapshot_sha256','knowledge_fingerprint_sha256','original_runner_sha256','runner_sha256','collector_sha256','v2_runner_sha256','v2_collector_sha256','ledger_verifier_sha256','embedding_cache_refs','stop_policy','budget_vnd')
REQUIRED=('review_reconciled','server_db_verified','method_lock_approved','runtime_reviewed','provider_authorized','qa_logging_authorized','split_manifest_verified','data_terms_approved','billing_tier_verified')
REFERENCES=('approved_by','quota_approval_reference','quota_review_reference','method_approval_reference','split_approval_reference','data_terms_reference','runtime_approval_reference','free_project_reference')


def load(p): return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def timestamp(): return datetime.now(timezone.utc).isoformat()
def check_hash(p,h):
    need(isinstance(h,str) and len(h)==64 and dev.sha(Path(p))==h,'Hash mismatch: '+Path(p).name)


def validate_lock(args,root):
    lock_path=ledger.private(args.lock,root); check_hash(lock_path,args.lock_sha256); lock=load(lock_path)
    template=load(root/TEMPLATE)
    need(lock.get('status')=='EXECUTION_LOCKED' and lock.get('locked') is True,'Execution not authorized')
    need(all(lock.get(k) is True for k in REQUIRED),'Missing explicit approval')
    need(lock.get('approved_by_members')==['Thu','Vi'] and lock.get('billing_tier')=='free','Two-person Free Tier approval required')
    need(all(isinstance(lock.get(k),str) and lock[k].strip() for k in REFERENCES),'Missing approval reference')
    need(all(k in lock and lock[k]==template[k] for k in FIXED),'Locked method/evidence differs from candidate')
    need(lock['stop_policy']==STOP and lock['models']==list(dev.MODELS) and lock['interval_seconds']==15.0 and lock['max_requests_by_split']=={'main':228,'challenge':72},'Protocol mismatch')
    need(lock['protocol']=='province-assisted' and lock['provider']=='gemini' and lock['demo_method']=='rule_based','Protocol mismatch')
    need(type(lock['budget_vnd']) in (int,float) and lock['budget_vnd']==0,'Free Tier budget must be zero')
    # Historical evidence must be byte-identical. Only two provider-related source paths may differ.
    for name,key in [('E3_config_snapshot.json','config_sha256'),('evaluation/E3_evaluation_rubric.md','rubric_sha256'),('E3_runtime_evidence.json','runtime_evidence_sha256'),('E3_database_restore_evidence.json','restore_evidence_sha256'),('database_snapshot.dump','database_snapshot_sha256')]: check_hash(root/REPORT/name,lock[key])
    cfg=load(root/REPORT/'E3_config_snapshot.json')
    expected=cfg['source_verification']['dev_sha256']|cfg['source_verification']['additional_uploaded_hashes_not_in_dev_manifest']
    need(expected[PROVIDER]==BASE_PROVIDER and TELEMETRY not in expected,'Unexpected historical provider')
    expected[PROVIDER]=lock['source_hashes'][PROVIDER]; expected[TELEMETRY]=lock['source_hashes'][TELEMETRY]
    need(expected==lock['source_hashes'],'Unexpected source delta')
    for rel,digest in expected.items(): check_hash(root/rel,digest)
    check_hash(root/SCRIPT/'run_e3_dev.py',v2.DEV_RUNNER_SHA)
    for name,key in [('run_e3_test.py','original_runner_sha256'),('run_e3_test_guarded_v4.py','runner_sha256'),('collect_e3_run_evidence_v3.cjs','collector_sha256'),('e3_ledger_v4.py','ledger_verifier_sha256')]:check_hash(root/SCRIPT/name,lock[key])
    check_hash(root/SCRIPT/'run_e3_test_guarded_v2.py',V2_RUNNER);check_hash(root/SCRIPT/'collect_e3_run_evidence.cjs',V2_COLLECTOR)
    need(lock['v2_runner_sha256']==V2_RUNNER and lock['v2_collector_sha256']==V2_COLLECTOR,'Historical runner mismatch')
    need(lock['dataset_sha256']==dev.DATASET_SHA,'Dataset identity mismatch');check_hash(args.dataset,dev.DATASET_SHA)
    check_hash(ledger.private(args.split_manifest,root),lock['split_manifest_sha256'])
    development=v2.development_rows(args.dataset); rows={}; overlaps={}
    for split,p in [('main',args.main_input),('challenge',args.challenge_input)]:
        p=ledger.private(p,root);check_hash(p,lock['input_sha256'][split]);rows[split]=v2.validate(v2.read_jsonl(p),v2.COUNTS[split]);overlaps[split]=v2.overlaps(rows[split],development)
        need(not overlaps[split]['id'] and (split!='main' or not any(overlaps[split].values())),'Development overlap not permitted')
        if split=='challenge' and any(overlaps[split].values()):need(lock.get('challenge_overlap_acknowledged') is True,'Challenge overlap requires approval')
    overlaps['main_challenge']=v2.overlaps(rows['main'],rows['challenge']);need(not overlaps['main_challenge']['id'],'Cross-split duplicate ID')
    if any(overlaps['main_challenge'].values()):need(lock.get('main_challenge_overlap_acknowledged') is True and isinstance(lock.get('main_challenge_overlap_reference'),str) and lock['main_challenge_overlap_reference'].strip(),'Cross-split overlap requires documented approval')
    c,p=ledger.config_read(args.telemetry_config,root,lock)
    return lock,rows,overlaps,c,p


def probe(root,out,args,lock):
    need(os.environ.get('NORMALIZE_VN')=='true','NORMALIZE_VN=true required in runner shell')
    subprocess.run(['node',str(root/SCRIPT/'collect_e3_run_evidence_v3.cjs'),str(out),str(args.lock.resolve())],cwd=root,check=True)
    e=load(out);ref=load(root/REPORT/'E3_runtime_evidence.json')
    need(e['backend_config_and_docker_fingerprint_match'] and e['archive_hash_matches_snapshot'] and all(x['match'] for x in e['source_hashes'].values()),'Live database/source evidence mismatch')
    for k in ('knowledge_fingerprint_sha256','backend_config_db','docker_db','flags_in_probe_process','archive_sha256','test_runner_sha256'):need(e[k]==ref[k],'Historical evidence mismatch: '+k)
    expected=dict(lock['source_hashes']);expected[SCRIPT+'run_e3_dev.py']=v2.DEV_RUNNER_SHA
    need({k:v['actual'] for k,v in e['source_hashes'].items()}==expected,'Live source mismatch')
    need(e['knowledge_fingerprint_sha256']==lock['knowledge_fingerprint_sha256'] and e['lock_sha256']==args.lock_sha256,'Fingerprint/lock mismatch')
    return dev.sha(out)


def listener_pid():
    # Windows target environment. Match port ownership to opt-in provider session.
    need(os.name=='nt','Formal runner currently requires Windows listener verification')
    ps="@(Get-NetTCPConnection -State Listen -LocalPort 3000 -ErrorAction Stop | Select-Object -ExpandProperty OwningProcess -Unique) | ConvertTo-Json -Compress"
    raw=subprocess.check_output(['powershell.exe','-NoProfile','-NonInteractive','-Command',ps],text=True,timeout=20)
    p=json.loads(raw);p=p if isinstance(p,list) else [p]
    need(len(p)==1 and type(p[0]) is int and p[0]>0,'Port 3000 must belong to exactly one PID')
    return p[0]


def verify_listener(s):need(listener_pid()==s['pid'],'Backend listener differs from telemetry session')


def freeze(run):
    paths=sorted(run.iterdir()); (run/'SHA256SUMS.txt').write_text(''.join(f'{dev.sha(p)}  {p.name}\n' for p in paths),encoding='ascii')
    zpath=run.with_suffix('.zip')
    with zipfile.ZipFile(zpath,'x',compression=zipfile.ZIP_DEFLATED) as z:
        for p in sorted(run.iterdir()):z.write(p,p.name)
    print('RESULTS:',zpath,'SHA256:',dev.sha(zpath),flush=True)
    return zpath


def run_split(args,root,split,rows,overlap,lock,c,ledger_path,previous,next_start,previous_log):
    run=args.output.resolve()/split;run.mkdir(exist_ok=False)
    manifest={'status':'in_progress','split':split,'started_utc':timestamp(),'lock_sha256':args.lock_sha256,'runner_sha256':dev.sha(Path(__file__)),'input_sha256':lock['input_sha256'][split],'dataset_sha256':lock['dataset_sha256'],'telemetry_session_id':c['session_id'],'telemetry_config_sha256':lock['telemetry_config_sha256'],'billing_tier':'free','models':list(dev.MODELS),'provider':'gemini','protocol':'province-assisted','interval_seconds':15.0,'expected_rows':len(rows)*3,'overlap':overlap,'git_commit':dev.git(root,'rev-parse','HEAD'),'git_status_porcelain':dev.git(root,'status','--porcelain'),'stop_policy':STOP,'timing':'Client wall time, sequential, no client retry; backend may retry 429/503 (shared maximum 2 retries)','sdk_attempts_before':len(previous['attempts']),'estimated_reservation_before_vnd':previous['reserved_vnd']}
    dev.dump(run/'manifest.json',manifest)
    seen=set();results=[];stopped=None;post_error=None;log_error=None;before_log=None;current=previous;failed_boundary=None;end=None
    try:
        manifest['pre_evidence_sha256']=probe(root,run/'pre_evidence.json',args,lock)
        verify_listener(current);before_log=v2.log_snapshot();dev.dump(run/'qa_logs_before.json',before_log)
        need(before_log==previous_log,'QA logs changed between split boundaries')
        need(ledger.snapshot(ledger_path,c,lock['telemetry_config_sha256'],current['raw'])['raw']==current['raw'],'Unexpected invocation before split')
        (run/'telemetry_before.jsonl').write_bytes(current['raw'])
        with (run/'predictions.jsonl').open('x',encoding='utf-8') as out:
            for model in dev.MODELS:
                for row in rows:
                    time.sleep(max(0,next_start-time.monotonic()))
                    observed=ledger.snapshot(ledger_path,c,lock['telemetry_config_sha256'],current['raw']);need(observed['raw']==current['raw'],'Unexpected invocation between requests')
                    need(not observed['stopped'] and observed['reserved_vnd']<=c['budget_vnd']+1e-7,'Quota stop')
                    next_start=time.monotonic()+15.0
                    rec=v2.collect(row,model);results.append(rec)
                    # Preserve even a failed response before stopping. No raw answers in console.
                    try:
                        stop=v2.stop_reason(rec,seen,before_log['max_id']);need(not stop,stop or '')
                        after=ledger.snapshot(ledger_path,c,lock['telemetry_config_sha256'],current['raw'])
                        rec['telemetry']=ledger.reconcile(rec,current,after,c);current=after
                    except Exception as exc:
                        stopped='REQUEST_VERIFICATION:'+str(exc) if isinstance(exc,ValueError) and str(exc) in ('API_OR_TRANSPORT_ERROR','MISSING_OR_INVALID_QA_LOG_ID','DUPLICATE_QA_LOG_ID') else 'REQUEST_TELEMETRY_OR_LOG_FAILURE:'+type(exc).__name__
                        rec['telemetry']=None
                        # Observe the ledger at the failed request boundary without crediting
                        # it as a successfully reconciled request. Never continue this split.
                        try:
                            failed_boundary=ledger.snapshot(ledger_path,c,lock['telemetry_config_sha256'],current['raw'])
                        except Exception:
                            failed_boundary=None
                    out.write(json.dumps(rec,ensure_ascii=False)+'\n');out.flush();os.fsync(out.fileno())
                    print(f'{split} {len(results)}/{len(rows)*3} {model} '+('STOP' if stopped else 'OK'),flush=True)
                    if stopped:break
                if stopped:break
    except KeyboardInterrupt:stopped='OPERATOR_INTERRUPT'
    except Exception as exc:stopped='RUNNER_EXCEPTION:'+type(exc).__name__
    if before_log is not None:
        try:
            after_log=v2.log_snapshot(before_log['max_id']);dev.dump(run/'qa_logs_after.json',after_log)
            if after_log['count']-before_log['count']!=len(seen) or sorted(after_log['new_ids'])!=sorted(seen):log_error='QA_LOG_COUNT_OR_ID_MISMATCH'
        except Exception as exc:log_error=type(exc).__name__
    try:
        end=ledger.snapshot(ledger_path,c,lock['telemetry_config_sha256'],current['raw'])
        (run/'telemetry_after.jsonl').write_bytes(end['raw']);verify_listener(end)
        boundary=failed_boundary if failed_boundary is not None else current
        need(end['raw']==boundary['raw'],'Unexpected unmatched invocation at split end')
        manifest['post_evidence_sha256']=probe(root,run/'post_evidence.json',args,lock)
        need(ledger.snapshot(ledger_path,c,lock['telemetry_config_sha256'],end['raw'])['raw']==end['raw'],'Unexpected invocation during post-probe')
    except Exception as exc:post_error=type(exc).__name__
    # Save raw technical ledger even on failure; may contain an incomplete attempt. No question/answer in ledger.
    if not (run/'telemetry_after.jsonl').exists() and ledger_path.is_file():(run/'telemetry_after.jsonl').write_bytes(ledger_path.read_bytes())
    pred=run/'predictions.jsonl'
    if not pred.exists():pred.touch(exist_ok=False)
    fields=[k for k in results[0] if k!='raw_response'] if results else ['id','model','success','telemetry']
    with (run/'predictions.csv').open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
        for r in results:w.writerow({k:json.dumps(r.get(k),ensure_ascii=False) if isinstance(r.get(k),(dict,list)) else r.get(k) for k in fields})
    summary=[]
    for model in dev.MODELS:
        rs=[r for r in results if r['model']==model]; ts=[r['telemetry'] for r in rs if r.get('telemetry') is not None]
        summary.append({'model':model,'attempted':len(rs),'api_success':sum(r['success'] for r in rs),'api_errors':sum(not r['success'] for r in rs),'no_answer':sum(r['success'] and r['answer_type']=='no_answer' for r in rs),'reconciled_requests':len(ts),'sdk_invocations':sum(t['sdk_invocations'] for t in ts),'retry_count':sum(t['retry_count'] for t in ts),'unknown_usage_attempts':sum(t['usage_unknown_attempts'] for t in ts),'known_estimated_vnd':sum(t['known_estimated_vnd'] for t in ts),'known_input_tokens':sum(t['known_input_tokens'] for t in ts),'known_output_tokens':sum(t['known_output_tokens'] for t in ts),'known_thinking_tokens':sum(t['known_thinking_tokens'] for t in ts)})
    dev.dump(run/'summary.json',summary)
    complete=not(stopped or post_error or log_error) and len(results)==len(rows)*3 and all(r['success'] and r.get('telemetry') is not None for r in results)
    manifest.update(status='complete' if complete else 'aborted_not_for_scoring',finished_utc=timestamp(),actual_rows=len(results),stop_reason=stopped,post_verification_error=post_error,logging_verification_error=log_error,verified_response_log_ids=len(seen),predictions_sha256=dev.sha(pred),sdk_attempts_after=len(end['attempts']) if end is not None else None,sdk_attempts_reconciled_after=len(current['attempts']),sdk_attempts_unreconciled_after=len(end['attempts'])-len(current['attempts']) if end is not None else None,estimated_reservation_after_vnd=end['reserved_vnd'] if end is not None else None)
    if (run/'telemetry_after.jsonl').exists():manifest['telemetry_after_sha256']=dev.sha(run/'telemetry_after.jsonl')
    dev.dump(run/'manifest.json',manifest);z=freeze(run)
    if not complete:raise SystemExit('Split failed: quarantine entire session; no resume or scoring without review.')
    return current,next_start,z,{k:after_log[k] for k in ('database','count','max_id')}


def runtime_evidence(root,s):
    runtime={'python':sys.version.split()[0],'node':subprocess.check_output(['node','--version'],text=True,timeout=20).strip(),'gemini_sdk_on_disk':load(root/'backend/node_modules/@google/generative-ai/package.json')['version'],'cohere_sdk_on_disk':load(root/'backend/node_modules/cohere-ai/package.json')['version'],'listener_pid':s['pid']}
    return runtime


def formal(args):
    root=Path.cwd().resolve();need(args.confirm_run,'Explicit --confirm-run required')
    need(all(getattr(args,k) for k in ('lock','lock_sha256','main_input','challenge_input','split_manifest','telemetry_config','output')),'Missing formal arguments')
    lock,rows,overlaps,c,p=validate_lock(args,root)
    out=ledger.private(args.output,root,False);need(not out.exists(),'Output session already exists; no resume')
    s=ledger.snapshot(p,c,lock['telemetry_config_sha256']);need(not s['attempts'] and not s['stopped'],'Fresh telemetry session required');verify_listener(s)
    status,health,_=dev.request(v2.API+'/health');need(status==200 and health.get('success') is True and health.get('data',{}).get('db')=='connected','Health FAIL')
    out.mkdir(parents=True,exist_ok=False);args.output=out
    runtime=runtime_evidence(root,s)
    need(runtime['python']=='3.12.0' and runtime['node']=='v24.13.0' and runtime['gemini_sdk_on_disk']=='0.24.1' and runtime['cohere_sdk_on_disk']=='8.0.0','Runtime differs from verified environment')
    dev.dump(out/'session_runtime.json',runtime)
    dev.dump(out/'session.json',{'status':'in_progress','lock_sha256':args.lock_sha256,'telemetry_session_id':c['session_id'],'started_utc':timestamp(),'billing_tier':'free','quota':{k:c[k] for k in ledger.QUOTA_KEYS[1:]},'health':health,'overlap':overlaps})
    initial_log=v2.log_snapshot();dev.dump(out/'session_qa_logs_before.json',initial_log)
    try:
        s,next_start,z1,main_log=run_split(args,root,'main',rows['main'],overlaps['main'],lock,c,p,s,0,initial_log)
        # No split switch or new ledger, no reset of reserve/attempt counts, same 15s spacing.
        s,_,z2,last_log=run_split(args,root,'challenge',rows['challenge'],overlaps['challenge'],lock,c,p,s,next_start,main_log)
        need(v2.log_snapshot()==last_log and last_log['count']-initial_log['count']==300,'Session log continuity failed; quarantine')
        need(ledger.snapshot(p,c,lock['telemetry_config_sha256'],s['raw'])['raw']==s['raw'],'Session ledger changed; quarantine')
        dev.dump(out/'session_qa_logs_after.json',last_log)
        dev.dump(out/'session_complete.json',{'status':'complete','lock_sha256':args.lock_sha256,'telemetry_session_id':c['session_id'],'finished_utc':timestamp(),'total_http_qa':300,'billing_tier':'free','quota':{k:c[k] for k in ledger.QUOTA_KEYS[1:]},'total_sdk_invocations':len(s['attempts']),'known_estimated_vnd':sum(a['end']['estimated_vnd'] or 0 for a in s['attempts']),'unknown_usage_attempts':sum(a['end']['unknown_usage'] for a in s['attempts']),'cumulative_reserved_vnd':s['reserved_vnd'],'final_ledger_sha256':s['sha256'],'archives':{z1.name:dev.sha(z1),z2.name:dev.sha(z2)}})
    except (Exception, SystemExit, KeyboardInterrupt) as exc:
        dev.dump(out/'session_aborted.json',{'status':'aborted_not_for_scoring','lock_sha256':args.lock_sha256,'telemetry_session_id':c['session_id'],'finished_utc':timestamp(),'error_type':type(exc).__name__})
        raise
    print('E3 SESSION COMPLETE; 300 HTTP QA; no scores. Freeze artifacts; stop dedicated backend.')


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--mode',choices=('offline_check','formal'),default='offline_check');p.add_argument('--dataset',type=Path,required=True)
    for key in ('lock','main-input','challenge-input','split-manifest','telemetry-config','output'):p.add_argument('--'+key,type=Path)
    p.add_argument('--lock-sha256');p.add_argument('--confirm-run',action='store_true');a=p.parse_args()
    if a.mode=='offline_check':
        need(not any(getattr(a,k) for k in ('lock','lock_sha256','main_input','challenge_input','split_manifest','telemetry_config','output','confirm_run')),'Offline mode accepts only dataset')
        check_hash(Path(v2.__file__),V2_RUNNER);check_hash(Path(dev.__file__),v2.DEV_RUNNER_SHA);v2.offline_check(a.dataset)
    else:formal(a)

if __name__=='__main__':main()
