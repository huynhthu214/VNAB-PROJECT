"""VNAB E3 independent runner. Run at repository root; requires run_e3_dev.py beside it.
Default offline check never calls an API. Formal test requires an explicit, approved lock.
Candidate v2: fail-fast, log reconciliation, Free Tier only; not approved for formal use.
Input JSONL: id, group_id, province, question only.
"""
import argparse
import csv
import hashlib
import json
import time
import subprocess
import os
import unicodedata
import zipfile
from datetime import datetime, timezone
from pathlib import Path
import run_e3_dev as dev

KEYS = {'id', 'group_id', 'province', 'question'}
COUNTS = {'main': 76, 'challenge': 24}
PROVIDER = 'gemini'
INTERVAL = 15.0
API = 'http://localhost:3000/api/v1'
STOP_POLICY = 'first_api_or_logging_error_v1'

DEV_RUNNER_SHA = '0f97f6d071c15b160cf2621df5a6b042fb3edc84767c5fdeaab103cda91092b9'


def norm(s):
    return ' '.join(unicodedata.normalize('NFC', s).casefold().split())


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding='utf-8-sig').splitlines() if line.strip()]


def validate(rows, n):
    if len(rows) != n:
        raise ValueError(f'Expected {n} rows, found {len(rows)}')
    seen = set()
    for r in rows:
        if not isinstance(r, dict) or set(r) != KEYS:
            raise ValueError('Input must contain exactly id, group_id, province, question; no gold/context/type or extra fields.')
        if any(not isinstance(r[k], str) or not r[k].strip() for k in KEYS):
            raise ValueError('All four fields must be nonempty strings')
        if r['id'] in seen:
            raise ValueError('Duplicate id')
        seen.add(r['id'])
        if unicodedata.normalize('NFC', r['province']) not in dev.PROVINCES or len(r['question'].encode('utf-16-le'))//2 > 500:
            raise ValueError(f'Invalid province or question length: {r["id"]}')
    return rows


def development_rows(path):
    if dev.sha(path) != dev.DATASET_SHA:
        raise ValueError('Frozen train/dev ZIP SHA mismatch')
    with zipfile.ZipFile(path) as z:
        return [json.loads(line) for name in ('qa_train.jsonl','qa_dev.jsonl') for line in z.read(name).decode('utf-8-sig').splitlines() if line.strip()]


def overlaps(rows, development):
    return {k: len({norm(r[k]) for r in rows} & {norm(r[k]) for r in development}) for k in ('id','group_id','question')}


def payload(row, model):
    code = dev.PROVINCES[unicodedata.normalize('NFC', row['province'])]
    body = {'question': row['question'], 'model': model, 'llm_provider': PROVIDER}
    if code is not None:
        body['province_code'] = code
    return body, code


def collect(row, model, call=dev.request):
    body, code = payload(row, model)
    status, response, elapsed = call(API+'/qa/ask', body)
    data = response.get('data')
    data = data if isinstance(data, dict) else {}
    ok = status == 200 and response.get('success') is True and data.get('answer_type') in ('structured_lookup','rag_generated','no_answer')
    rec = {'id':row['id'], 'province_code':code, 'model':model, 'question':row['question'], 'http_status':status, 'success':ok}
    rec.update({k:data.get(k) for k in ('answer','answer_type','suggestion','sources','qa_log_id','input_tokens','output_tokens','confidence')})
    rec.update({'latency_ms':round(elapsed,3), 'error':None if ok else response.get('error_code',response.get('transport_error','INVALID_RESPONSE')), 'raw_response':response})
    return rec


def offline_check(dataset):
    rows = dev.read_dev(dataset)
    rows = [{k:r[k] for k in KEYS} for r in [next(r for r in rows if r['type']==t) for t in dev.SMOKE_TYPES]]
    validate(rows,5)
    calls=[]
    def mock(url, body):
        assert url == API+'/qa/ask'
        assert set(body) in ({'question','model','llm_provider'}, {'question','model','llm_provider','province_code'})
        calls.append(body)
        return 200, {'success':True,'data':{'answer':'MOCK ONLY','answer_type':'structured_lookup','sources':[]}}, 0.0
    results=[collect(r,m,mock) for m in dev.MODELS for r in rows]
    assert len(calls)==len(results)==15 and all(r['success'] for r in results)
    assert sum('province_code' not in b for b in calls)==3
    try:
        validate([dict(rows[0], answer_text='forbidden')]+rows[1:],5)
    except ValueError:
        pass
    else:
        raise AssertionError('Gold field not rejected')
    err=collect(rows[0],dev.MODELS[0],lambda u,b:(503,{'success':False,'error_code':'MOCK_503'},1.0))
    assert not err['success'] and err['error']=='MOCK_503'
    print('DATASET OK: 50 dev questions (frozen SHA-256)')
    print('MOCK PAYLOAD OK: 15/15 (5 dev questions x 3 methods)')
    print('GOLD FIELD REJECTION OK; NO_SCOPE OK; ERROR HANDLING OK')
    print('OFFLINE CHECK: PASS (0 real API calls; no quality score)')


def approved_lock(path, root, split, test_input, rows, dataset):
    lock=json.loads(path.read_text(encoding='utf-8-sig'))
    if lock.get('locked') is not True or lock.get('review_reconciled') is not True or lock.get('server_db_verified') is not True:
        raise ValueError('Formal test blocked: need approved E3 lock, reconciled dev review, and verified live server/database')
    if not all(isinstance(lock.get(k),str) and lock[k].strip() for k in ('approved_by','rubric_sha256','demo_method','database_snapshot_sha256','runner_sha256')):
        raise ValueError('Missing lock approval/evidence fields')
    if lock['demo_method'] not in dev.MODELS or lock['runner_sha256']!=dev.sha(Path(__file__)):
        raise ValueError('Demo method or runner hash mismatch')
    if lock.get('input_sha256',{}).get(split)!=dev.sha(test_input):
        raise ValueError('Test input hash does not match approved lock')
    if lock.get('provider')!=PROVIDER or lock.get('interval_seconds')!=INTERVAL or lock.get('models')!=list(dev.MODELS):
        raise ValueError('Protocol mismatch')
    if lock.get('dataset_sha256')!=dev.DATASET_SHA or dev.sha(dataset)!=dev.DATASET_SHA:
        raise ValueError('Development dataset mismatch')
    snap=root/'research/reports/E3/E3_config_snapshot.json'
    config=json.loads(snap.read_text(encoding='utf-8-sig'))
    expected=config['source_verification']['dev_sha256'] | config['source_verification']['additional_uploaded_hashes_not_in_dev_manifest']
    if lock.get('source_hashes')!=expected:
        raise ValueError('Lock source hashes differ from saved configuration')
    for name, value in expected.items():
        if not (root/name).is_file() or dev.sha(root/name)!=value:
            raise ValueError(f'Source mismatch: {name}')
    archive=root/'research/reports/E3/database_snapshot.dump'
    if not archive.is_file() or dev.sha(archive)!=lock['database_snapshot_sha256'] or lock['database_snapshot_sha256']!=config['database']['archive']['sha256_reported']:
        raise ValueError('Database archive checksum mismatch')
    if dev.sha(Path(dev.__file__))!=DEV_RUNNER_SHA:
        raise ValueError('Dev runner changed')
    overlap=overlaps(rows,development_rows(dataset))
    if overlap['id'] or (split=='main' and any(overlap.values())):
        raise ValueError(f'Input overlaps development: {overlap}')
    if split=='challenge' and any(overlap.values()) and lock.get('challenge_overlap_acknowledged') is not True:
        raise ValueError(f'Challenge overlap requires explicit acknowledgement: {overlap}')
    required = ('provider_authorized', 'qa_logging_authorized', 'method_lock_approved', 'split_manifest_verified', 'runtime_reviewed')
    if not all(lock.get(k) is True for k in required):
        raise ValueError('Missing explicit approvals for provider/logging/method/split/runtime')
    if lock.get('approved_by_members') != ['Thu','Vi'] or lock.get('protocol') != 'province-assisted':
        raise ValueError('Two-person approval and province-assisted protocol required')
    if not isinstance(lock.get('budget_approval_reference'),str) or not lock['budget_approval_reference'].strip():
        raise ValueError('Budget approval required; monetary cap must be monitored externally')
    if lock.get('stop_policy') != STOP_POLICY or lock.get('billing_tier') != 'free' or lock.get('data_terms_approved') is not True:
        raise ValueError('Candidate v2 requires approved fail-fast policy and Free Tier data terms')
    if not isinstance(lock.get('quota_review_reference'), str) or not lock['quota_review_reference'].strip():
        raise ValueError('External quota review reference required; recheck before each split')
    if lock.get('demo_method') != 'rule_based' or lock.get('max_requests_by_split') != {'main':228,'challenge':72}:
        raise ValueError('Demo/request budget mismatch')
    for rel,key in [('research/reports/E3/E3_config_snapshot.json','config_sha256'),('research/reports/E3/evaluation/E3_evaluation_rubric.md','rubric_sha256'),('research/reports/E3/E3_runtime_evidence.json','runtime_evidence_sha256'),('research/reports/E3/E3_database_restore_evidence.json','restore_evidence_sha256'),('research/scripts/collect_e3_run_evidence.cjs','collector_sha256'),('research/scripts/run_e3_test.py','original_runner_sha256')]:
        if dev.sha(root/rel) != lock.get(key): raise ValueError(f'Lock evidence mismatch: {rel}')
    if lock.get('knowledge_fingerprint_sha256') != json.loads((root/'research/reports/E3/E3_runtime_evidence.json').read_text(encoding='utf-8-sig'))['knowledge_fingerprint_sha256']:
        raise ValueError('Reference fingerprint mismatch')
    return lock, overlap


def probe(root, out, lock):
    if os.environ.get('NORMALIZE_VN') != 'true': raise ValueError('Set NORMALIZE_VN=true in runner shell')
    subprocess.run(['node', str(root/'research/scripts/collect_e3_run_evidence.cjs'), str(out)], cwd=root, check=True)
    evidence=json.loads(out.read_text(encoding='utf-8-sig'))
    reference=json.loads((root/'research/reports/E3/E3_runtime_evidence.json').read_text(encoding='utf-8-sig'))
    if not evidence['backend_config_and_docker_fingerprint_match'] or not evidence['archive_hash_matches_snapshot'] or not all(v['match'] for v in evidence['source_hashes'].values()):
        raise ValueError('Live database or source mismatch')
    for key in ('knowledge_fingerprint_sha256','backend_config_db','docker_db','flags_in_probe_process','archive_sha256','source_hashes','test_runner_sha256'):
        if evidence[key]!=reference[key]: raise ValueError('Live evidence mismatch: '+key)
    if evidence['knowledge_fingerprint_sha256']!=lock['knowledge_fingerprint_sha256']:
        raise ValueError('Locked fingerprint mismatch')
    return dev.sha(out)


def log_snapshot(after_id=None):
    # Docker database identity/config is separately verified by probe and runtime review.
    # Read-only; never export questions/answers. IDs are integer SERIAL in schema.sql.
    if after_id is not None and (type(after_id) is not int or after_id < 0):
        raise ValueError('Invalid qa_logs watermark')
    extra = (", 'new_ids', (SELECT coalesce(jsonb_agg(id ORDER BY id), '[]'::jsonb) "
             "FROM public.qa_logs WHERE id > %d)" % after_id) if after_id is not None else ''
    sql = ("BEGIN READ ONLY; SELECT jsonb_build_object('database', current_database(), "
           "'count', count(*), 'max_id', coalesce(max(id),0)" + extra +
           ") FROM public.qa_logs; ROLLBACK;")
    raw = subprocess.check_output(['docker','exec','-i','done_team_db','psql','-X','-qAt',
                                   '-v','ON_ERROR_STOP=1','-U','postgres','-d','done_team_db'],
                                  input=sql, text=True, timeout=30)
    obj = json.loads(raw)
    if obj['database'] != 'done_team_db' or any(type(obj[k]) is not int or obj[k]<0 for k in ('count','max_id')):
        raise ValueError('Unexpected qa_logs snapshot')
    return obj


def stop_reason(rec, seen, watermark):
    if not rec['success']:
        return 'API_OR_TRANSPORT_ERROR'
    log_id = rec.get('qa_log_id')
    if type(log_id) is not int or log_id <= watermark:
        return 'MISSING_OR_INVALID_QA_LOG_ID'
    if log_id in seen:
        return 'DUPLICATE_QA_LOG_ID'
    seen.add(log_id)
    return None


def run_formal(args):
    if not args.confirm_run or not args.input or not args.lock:
        raise ValueError('Formal run requires --input, --lock, --confirm-run')
    rows=validate(read_jsonl(args.input),COUNTS[args.mode])
    root=Path.cwd()
    if root in args.input.resolve().parents or root in args.lock.resolve().parents:
        raise ValueError('Keep input and final execution lock outside repository')
    lock,overlap=approved_lock(args.lock,root,args.mode,args.input,rows,args.dataset)
    if root == args.output.resolve() or root in args.output.resolve().parents:
        raise ValueError('Formal output must be outside repository')
    status,health,_=dev.request(API+'/health')
    if status!=200 or health.get('success') is not True or health.get('data',{}).get('db')!='connected':
        raise ValueError(f'Backend health FAIL: {status}')
    if args.output.exists() and any(args.output.glob(args.mode+'_*')):
        raise ValueError('Existing split run in this output directory; no silent rerun')
    run=args.output / (args.mode+'_'+datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S_%f'))
    run.mkdir(parents=True,exist_ok=False)
    pre_sha=probe(root,run/'pre_evidence.json',lock)
    before = log_snapshot()
    dev.dump(run/'qa_logs_before.json', before)
    manifest={'pre_evidence_sha256':pre_sha,'split':args.mode,'input_sha256':dev.sha(args.input),'lock_sha256':dev.sha(args.lock),'runner_sha256':dev.sha(Path(__file__)),'dev_runner_sha256':dev.sha(Path(dev.__file__)),'git_commit':dev.git(root,'rev-parse','HEAD'),'git_status_porcelain':dev.git(root,'status','--porcelain'),'provider':PROVIDER,'models':list(dev.MODELS),'interval_seconds':INTERVAL,'question_count':len(rows),'expected_rows':len(rows)*3,'development_overlap':overlap,'health':health,'timing':'Client wall time, sequential, no controlled warmup, no client retry; backend may retry 429','scope_policy':'Use supplied province; omit province_code for Ngoài phạm vi','status':'in_progress','started_utc':datetime.now(timezone.utc).isoformat()}
    dev.dump(run/'manifest.json',manifest)
    results=[]; next_start=0.0; seen=set(); stopped=None
    try:
        with (run/'predictions.jsonl').open('x',encoding='utf-8') as out:
            for m in dev.MODELS:
                for row in rows:
                    time.sleep(max(0,next_start-time.monotonic())); next_start=time.monotonic()+INTERVAL
                    rec=collect(row,m); results.append(rec)
                    out.write(json.dumps(rec,ensure_ascii=False)+'\n'); out.flush()
                    print(f'{len(results)}/{len(rows)*3} {m} {rec["province_code"] or "NO_SCOPE"} {rec["answer_type"] if rec["success"] else rec["error"]}',flush=True)
                    stopped=stop_reason(rec,seen,before['max_id'])
                    if stopped: break
                if stopped: break
    except KeyboardInterrupt:
        stopped='OPERATOR_INTERRUPT'
    except Exception as exc:
        stopped='RUNNER_EXCEPTION:'+type(exc).__name__
    # An interrupted or failed request may still finish on the backend. Never resume automatically.
    log_error=None
    try:
        after=log_snapshot(before['max_id'])
        dev.dump(run/'qa_logs_after.json',after)
        if after['count']-before['count'] != len(seen) or sorted(after['new_ids']) != sorted(seen):
            log_error='QA_LOG_COUNT_OR_ID_MISMATCH'
    except Exception as exc:
        log_error='QA_LOG_POST_CHECK:'+type(exc).__name__
    manifest.update({'stop_reason':stopped,'logging_verification_error':log_error,
                     'qa_logs_before_count':before['count'],'verified_response_log_ids':len(seen),
                     'stop_policy':STOP_POLICY,'billing_tier':lock['billing_tier']})
    fields=[k for k in results[0] if k!='raw_response'] if results else ['id','province_code','model','question','http_status','success','answer','answer_type','suggestion','sources','qa_log_id','input_tokens','output_tokens','confidence','latency_ms','error']
    with (run/'predictions.csv').open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields); w.writeheader()
        for r in results:
            w.writerow({k:json.dumps(r[k],ensure_ascii=False) if isinstance(r[k],(dict,list)) else r[k] for k in fields})
    summary=[]
    for m in dev.MODELS:
        rs=[r for r in results if r['model']==m]
        summary.append({'model':m,'attempted':len(rs),'api_success':sum(r['success'] for r in rs),'api_errors':sum(not r['success'] for r in rs),'no_answer':sum(r['success'] and r['answer_type']=='no_answer' for r in rs)})
    dev.dump(run/'summary.json',summary)
    errors=sum(not r['success'] for r in results)
    post_error=None
    try:
        manifest['post_evidence_sha256']=probe(root,run/'post_evidence.json',lock)
    except Exception as exc:
        post_error=type(exc).__name__
    manifest['post_verification_error']=post_error
    manifest.update({'status':'invalid_post_verification' if post_error else ('aborted_not_for_scoring' if stopped or log_error or errors or len(results)!=manifest['expected_rows'] else 'complete'),'finished_utc':datetime.now(timezone.utc).isoformat(),'actual_rows':len(results),'api_errors':errors,'predictions_sha256':dev.sha(run/'predictions.jsonl')})
    dev.dump(run/'manifest.json',manifest)
    files=sorted(run.iterdir()); (run/'SHA256SUMS.txt').write_text(''.join(f'{dev.sha(f)}  {f.name}\n' for f in files),encoding='ascii')
    archive=run.with_suffix('.zip')
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED) as z:
        for f in sorted(run.iterdir()): z.write(f,f.name)
    print(json.dumps(summary,ensure_ascii=False,indent=2)); print('RESULTS:',archive.resolve()); print('No quality scores; gold stays separate.')
    if post_error: raise SystemExit('Post-run evidence failed; predictions quarantined; not valid for official scoring.')
    if manifest['status']!='complete': raise SystemExit('Run stopped or logging verification failed; quarantine; no automatic resume/rerun or official scoring.')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--mode',choices=('offline_check','main','challenge'),default='offline_check')
    p.add_argument('--dataset',type=Path,required=True,help='Frozen VNAB train/dev ZIP')
    p.add_argument('--input',type=Path)
    p.add_argument('--lock',type=Path)
    p.add_argument('--confirm-run',action='store_true')
    p.add_argument('--output',type=Path,default=Path('research/reports/E3'))
    a=p.parse_args()
    if a.mode=='offline_check':
        if a.input or a.lock or a.confirm_run: p.error('Offline check does not take test input/lock/confirm-run')
        if dev.sha(Path(dev.__file__))!=DEV_RUNNER_SHA: raise ValueError('Dev runner changed')
        offline_check(a.dataset)
    else: run_formal(a)

if __name__=='__main__':
    main()
