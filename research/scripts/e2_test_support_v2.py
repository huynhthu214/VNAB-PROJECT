"""E2 candidate: validate input, freeze C0 separately, grade after both ZIPs are frozen.
Run from repository root; private files outside repository. No API or model calls.
"""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import re
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[2]
HANDOFF = ROOT / 'research/verification_2026-11-30/e2_metric_handoff'
RELEASE = ROOT / 'research/handoff/v1.0/vnab-dataset-v1.0.zip'
BASE = ROOT / 'research/reports/E2/E2_test_prelock.json'
MEMBERS = ['Thu', 'Vi']
TYPES = {'T1': 23, 'T7': 6}
KEYS = {'id','group_id','province','type','source_doc','article_clause','question','context'}
MODULE_HASHES = {'context_only.py':'ed22b6675a78a7357635444f5296d735c0b88d06832282556b87cfaf51d64b9a',
                 'e2_metrics.py':'a4fe662e765571e1dd290b1bfa4ad0bb515a60745a8ff7b1f49f65fbf8c0e982'}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def digest(path):
    return sha(path.read_bytes())


def load(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def encoded(obj):
    return (json.dumps(obj, ensure_ascii=False, indent=2) + '\n').encode('utf-8')


def write_new(path, data):
    with path.open('xb') as f:
        f.write(data)


def private(*paths):
    for p in paths:
        p = p.resolve()
        require(p != ROOT and ROOT not in p.parents, 'Private path must be outside repository')


def jsonl(data):
    return [json.loads(line) for line in data.decode('utf-8-sig').splitlines() if line.strip()]


def check_source_files(lock):
    require(lock['module_sha256'] == MODULE_HASHES, 'Frozen module hashes differ')
    for name, expected in MODULE_HASHES.items():
        require(digest(HANDOFF / name) == expected, 'Module SHA mismatch: ' + name)
    for name, expected in lock['integration_sha256'].items():
        require(digest(ROOT / name) == expected, 'Integration SHA mismatch: ' + name)
    require(set(lock['integration_sha256']) == {
        'research/scripts/e2_test_support_v2.py',
        'research/scripts/grade_e2_test.py',
        'research/05_E2_AdminQA_Independent_Test.ipynb',
        'research/05b_E2_Test_Only.ipynb',
        'research/reports/E2/E2_test_prelock.json'}, 'Integration file list mismatch')
    require(digest(RELEASE) == lock['dev_zip_sha256'], 'Train/dev release SHA mismatch')
    sys.path.insert(0, str(HANDOFF))


def method_check(lock):
    base = load(BASE)
    # All historical config/checkpoint fields must remain unchanged.
    for key in ('checkpoint_selection_locked','checkpoint_manifest_sha256','locked_results_zip_sha256',
                'notebook_05_sha256','dev_zip_sha256','checkpoint_artifacts','config',
                'test_expected','primary_metric','grader_sha256'):
        require(lock[key] == base[key], 'Historical configuration changed: ' + key)
    require(lock['method_locked'] is True and lock['method_approved_by_members'] == MEMBERS
            and bool(lock['method_approval_reference']), 'Method approval missing')
    require(lock['context_only_baseline_approved'] is True and lock['methods'] == ['M1','M2','C0']
            and lock['metrics'] == ['strict_em','strict_f1','normalized_em','normalized_f1'], 'Method/metric mismatch')
    check_source_files(lock)


def verify_rows(rows, train_dev):
    from e2_metrics import norm
    require(len(rows) == 29 and Counter(r['type'] for r in rows) == TYPES, 'Unexpected input composition')
    for row in rows:
        require(set(row) == KEYS, 'Input schema must be input-only')
        for k in ('id','group_id','province','type','question','context'):
            require(isinstance(row[k],str) and bool(row[k].strip()), 'Invalid field: '+k)
    require(len({r['id'] for r in rows}) == 29, 'Duplicate IDs')
    for k in ('id','group_id','question','context'):
        canon = norm if k in ('question','context') else lambda x:x
        require(not ({canon(r[k]) for r in rows} & {canon(r[k]) for r in train_dev}), 'Train/dev overlap: '+k)
    return rows


def verify_input(path, expected):
    require(bool(re.fullmatch('[0-9a-f]{64}', expected)), 'Invalid input SHA')
    raw = path.read_bytes()
    require(sha(raw) == expected, 'Input SHA mismatch')
    with zipfile.ZipFile(RELEASE) as z:
        td = jsonl(z.read('qa_train.jsonl')) + jsonl(z.read('qa_dev.jsonl'))
    require(len(td) == 249, 'Unexpected train/dev size')
    return verify_rows(jsonl(raw), td)


def execution_check(path, method_path, expected_lock_sha):
    require(digest(path) == expected_lock_sha, 'Execution lock SHA mismatch')
    lock, method = load(path), load(method_path)
    method_check(method)
    require(method['locked'] is False and method['input_sha256'] is None, 'Method record must precede input')
    require(lock['method_lock_sha256'] == digest(method_path), 'Method lock SHA mismatch')
    mutable = {'status','locked','input_sha256','split_manifest_verified','approved_by_members',
               'method_lock_sha256','split_manifest_sha256','split_approval_reference','execution_approval_reference'}
    require({k:v for k,v in lock.items() if k not in mutable} ==
            {k:v for k,v in method.items() if k not in mutable}, 'Method changed after lock')
    require(lock['locked'] is True and lock['approved_by_members'] == MEMBERS
            and lock['split_manifest_verified'] is True and lock['test_loaded'] is False
            and bool(lock['execution_approval_reference']) and bool(lock['split_approval_reference'])
            and bool(re.fullmatch('[0-9a-f]{64}',lock['split_manifest_sha256'])), 'Execution/split approval missing')
    return lock


def c0_predictions(rows):
    from context_only import context_reader
    return [{**{k:r[k] for k in sorted(KEYS-{'context'})}, 'method':'C0',
             'prediction':context_reader(r['context'])} for r in rows]


def read_model_zip(path, lock, lock_sha):
    with zipfile.ZipFile(path) as z:
        names = ['prediction_manifest.json','predictions.json','M1_predictions.csv','M2_predictions.csv']
        require(sorted(z.namelist()) == sorted(names), 'Unexpected M1/M2 ZIP entries')
        m = json.loads(z.read(names[0]))
        expected = {'mode':'test_predict','test_loaded':True,'gold_test_loaded':False,
            'execution_lock_sha256':lock_sha,'input_sha256':lock['input_sha256'],'locked_manifest_sha256':lock['checkpoint_manifest_sha256'],
            'dev_zip_sha256':lock['dev_zip_sha256'],'samples':29,'predictions':58,'types':TYPES,
            'qa_settings':lock['config']['qa_settings'],'model_artifacts':lock['checkpoint_artifacts'],
            'metric_normalization':lock['primary_metric'],'seed':lock['config']['seed']}
        require(all(m.get(k)==v for k,v in expected.items()), 'M1/M2 manifest mismatch')
        for name in names[1:]:
            require(sha(z.read(name)) == m['prediction_hashes'][name], 'M1/M2 member SHA mismatch')
        return json.loads(z.read('predictions.json'))


def score_all(rows, gold, model_preds, c0_preds):
    # Existing grader enforces exact gold spans, prediction metadata and pair coverage.
    import grade_e2_test as old
    from e2_metrics import scores
    result = []
    for preds, methods in ((model_preds, {'M1','M2'}),(c0_preds, {'C0'})):
        for r in old.evaluate(rows, gold, preds, models=methods):
            answers = json.loads(r['gold_answers'])
            strict = scores(r['prediction'], answers)
            require(strict == (r['em'],r['f1']), 'Strict metric disagreement')
            normalized = scores(r['prediction'], answers, True)
            result.append(dict(id=r['id'],method=r['method'],type=r['type'],province=r['province'],
                prediction=r['prediction'],gold_answers=r['gold_answers'],strict_em=strict[0],strict_f1=strict[1],
                normalized_em=normalized[0],normalized_f1=normalized[1]))
    return result


def aggregate(rows, keys):
    groups = {}
    for r in rows:
        groups.setdefault(tuple(r[k] for k in keys), []).append(r)
    return [{**dict(zip(keys,k)), 'samples':len(v), **{m+'_percent':100*sum(r[m] for r in v)/len(v)
            for m in ('strict_em','strict_f1','normalized_em','normalized_f1')}} for k,v in sorted(groups.items())]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='mode', required=True)
    p = sub.add_parser('prepare')
    for k in ('method','input','out'): p.add_argument('--'+k, type=Path, required=True)
    p.add_argument('--input-sha256', required=True)
    for mode in ('context','grade'):
        p = sub.add_parser(mode)
        for k in ('method','lock','input','out'): p.add_argument('--'+k, type=Path, required=True)
        p.add_argument('--lock-sha256', required=True)
        if mode == 'grade':
            for k in ('model-zip','context-zip','gold'): p.add_argument('--'+k,type=Path,required=True)
            for k in ('model-sha256','context-sha256'): p.add_argument('--'+k,required=True)
    a = parser.parse_args()
    require(Path.cwd().resolve() == ROOT, 'Run from repo root')
    private(*(v for v in vars(a).values() if isinstance(v,Path)))
    require(not a.out.exists(), 'Output already exists')
    if a.mode == 'prepare':
        method = load(a.method)
        method_check(method)
        require(method['locked'] is False and method['input_sha256'] is None, 'Expected method-only record')
        verify_input(a.input,a.input_sha256)
        lock = dict(method, status='INPUT_CHECKED_NOT_AUTHORIZED', input_sha256=a.input_sha256,
                    method_lock_sha256=digest(a.method), locked=False, approved_by_members=[],
                    split_manifest_verified=False, split_manifest_sha256=None,
                    split_approval_reference='',execution_approval_reference='')
        write_new(a.out,encoded(lock))
        print('INPUT CHECK PASS: 29, T1=23, T7=6; no exact ID/group/question/context overlap. NOT AUTHORIZED.')
        return
    lock = execution_check(a.lock,a.method,a.lock_sha256)
    rows = verify_input(a.input,lock['input_sha256'])
    if a.mode == 'context':
        raw = encoded(c0_predictions(rows))
        manifest = dict(method='C0', samples=29, gold_test_loaded=False, input_sha256=lock['input_sha256'],
                        execution_lock_sha256=a.lock_sha256, module_sha256=MODULE_HASHES['context_only.py'],
                        predictions_sha256=sha(raw))
        with zipfile.ZipFile(a.out,'x',compression=zipfile.ZIP_DEFLATED) as z:
            z.writestr('predictions.json',raw)
            z.writestr('prediction_manifest.json',encoded(manifest))
        print('C0 predictions: 29; ZIP SHA256:',digest(a.out))
        return
    # Check both communicated digests before opening gold.
    require(digest(a.model_zip)==a.model_sha256 and digest(a.context_zip)==a.context_sha256, 'Frozen ZIP digest mismatch')
    model = read_model_zip(a.model_zip,lock,a.lock_sha256)
    with zipfile.ZipFile(a.context_zip) as z:
        require(sorted(z.namelist()) == ['prediction_manifest.json','predictions.json'], 'Unexpected C0 ZIP entries')
        raw=z.read('predictions.json'); m=json.loads(z.read('prediction_manifest.json'))
        require(m == dict(method='C0',samples=29,gold_test_loaded=False,input_sha256=lock['input_sha256'],
                          execution_lock_sha256=a.lock_sha256,module_sha256=MODULE_HASHES['context_only.py'],
                          predictions_sha256=sha(raw)), 'C0 manifest mismatch')
        context=json.loads(raw)
    # No re-inference here; score only frozen predictions.
    gold_raw=a.gold.read_bytes()
    scored=score_all(rows,jsonl(gold_raw),model,context)
    require(len(scored)==87, 'Expected 87 scored pairs')
    a.out.mkdir(parents=True,exist_ok=False)
    for name, data in [('scored',scored),('overall',aggregate(scored,['method'])),
                       ('by_type',aggregate(scored,['method','type'])),('by_province',aggregate(scored,['method','province']))]:
        with (a.out/(name+'.csv')).open('x',encoding='utf-8-sig',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=list(data[0])); writer.writeheader(); writer.writerows(data)
    write_new(a.out/'grading_manifest.json',encoded(dict(predictions=87,input_sha256=lock['input_sha256'],
              model_zip_sha256=a.model_sha256,context_zip_sha256=a.context_sha256,gold_sha256=sha(gold_raw),
              execution_lock_sha256=a.lock_sha256,method_lock_sha256=lock['method_lock_sha256'],
              module_sha256=MODULE_HASHES,grader_sha256=digest(Path(__file__)))))
    print(json.dumps(aggregate(scored,['method']),ensure_ascii=False,indent=2))

if __name__ == '__main__':
    main()
