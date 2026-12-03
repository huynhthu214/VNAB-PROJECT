"""Score frozen E2 predictions offline. Gold stays with Vi. Python stdlib only."""
import argparse, collections, csv, hashlib, json, pathlib, unicodedata, zipfile
P=pathlib.Path
KEYS={'id','group_id','province','type','source_doc','article_clause','question','context'}
MODELS={'M1','M2'}
def sha(b):return hashlib.sha256(b).hexdigest()
def read_jsonl(b):return [json.loads(x) for x in b.decode('utf-8-sig').splitlines() if x.strip()]
def norm(s):return ' '.join(unicodedata.normalize('NFC',s).lower().split())
def score(p,g):
    p,g=norm(p),norm(g); a,b=p.split(),g.split(); em=int(p==g)
    return em, 2*sum((collections.Counter(a)&collections.Counter(b)).values())/(len(a)+len(b)) if a and b else float(a==b)
def keyed(rows):
    result={}
    for r in rows:
        if not isinstance(r.get('id'),str) or not r['id'] or r['id'] in result:raise ValueError('Invalid/duplicate id')
        result[r['id']]=r
    return result
def evaluate(inputs,golds,preds,models=MODELS):
    rows=keyed(inputs); gold=keyed(golds)
    if set(rows)!=set(gold):raise ValueError('Gold IDs mismatch')
    for id,r in rows.items():
        if set(r)!=KEYS:raise ValueError('Input schema mismatch')
        if set(gold[id])!={'id','answers'}:raise ValueError('Gold schema mismatch')
        a=gold[id]['answers']; texts=a['text']; offsets=a['answer_start']
        if not isinstance(texts,list) or not isinstance(offsets,list) or not texts or len(texts)!=len(offsets):raise ValueError('Invalid answer arrays')
        for t,o in zip(texts,offsets):
            if not isinstance(t,str) or not t.strip() or type(o)!=int or o<0 or r['context'][o:o+len(t)]!=t:raise ValueError('Gold span mismatch against raw input: '+id)
    seen=set(); out=[]
    for p in preds:
        id=p['id']; m=p['method']; k=(id,m)
        if id not in rows or m not in models or k in seen:raise ValueError('Prediction IDs/methods mismatch')
        seen.add(k); r=rows[id]
        if any(p.get(f)!=r[f] for f in KEYS-{'context'}):raise ValueError('Prediction metadata mismatch: '+id)
        if not isinstance(p['prediction'],str):raise ValueError('Prediction must be string')
        s=[score(p['prediction'],g) for g in gold[id]['answers']['text']]
        out.append(dict(id=id,method=m,type=r['type'],province=r['province'],prediction=p['prediction'],gold_answers=json.dumps(gold[id]['answers']['text'],ensure_ascii=False),em=max(x[0] for x in s),f1=max(x[1] for x in s)))
    if seen!={(id,m) for id in rows for m in models}:raise ValueError('Missing prediction pairs')
    return out
def aggregate(rows,keys):
    groups=collections.defaultdict(list)
    for r in rows:groups[tuple(r[k] for k in keys)].append(r)
    return [{**dict(zip(keys,k)), 'samples':len(v),'EM_percent':100*sum(r['em'] for r in v)/len(v),'F1_percent':100*sum(r['f1'] for r in v)/len(v)} for k,v in sorted(groups.items())]
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('predictions','input','gold','prelock','out'):p.add_argument('--'+k,type=P,required=True)
    p.add_argument('--prediction-sha256',required=True,help='Digest communicated before gold release')
    a=p.parse_args(); root=P.cwd().resolve()
    if any(root in x.resolve().parents or x.resolve()==root for x in (a.predictions,a.input,a.gold,a.out)):raise ValueError('Run from repository root; private data/results must stay outside repository')
    lock=json.loads(a.prelock.read_text(encoding='utf-8-sig')); b=a.input.read_bytes(); pb=a.predictions.read_bytes(); gb=a.gold.read_bytes()
    if lock.get('locked') is not True or lock.get('approved_by_members')!=['Thu','Vi'] or lock.get('split_manifest_verified') is not True:raise ValueError('E2 execution approval missing')
    if sha(b)!=lock['input_sha256'] or sha(pb)!=a.prediction_sha256.lower():raise ValueError('Frozen input/prediction hash mismatch')
    inputs=read_jsonl(b); gold=read_jsonl(gb)
    if len(inputs)!=29 or collections.Counter(r['type'] for r in inputs)!={'T1':23,'T7':6}:raise ValueError('Unexpected test composition; do not edit after test')
    with zipfile.ZipFile(a.predictions) as z:
        manifest=json.loads(z.read('prediction_manifest.json'))
        if manifest['mode']!='test_predict' or manifest['test_loaded'] is not True or manifest['gold_test_loaded'] is not False or manifest['input_sha256']!=sha(b) or manifest['locked_manifest_sha256']!=lock['checkpoint_manifest_sha256'] or manifest['dev_zip_sha256']!=lock['dev_zip_sha256']:raise ValueError('Inference manifest mismatch')
        if manifest['samples']!=29 or manifest['predictions']!=58 or manifest['types']!={'T1':23,'T7':6} or manifest['qa_settings']!=lock['config']['qa_settings'] or manifest['model_artifacts']!=lock['checkpoint_artifacts'] or manifest['metric_normalization']!=lock['primary_metric'] or manifest['seed']!=lock['config']['seed']:raise ValueError('Locked inference configuration mismatch')
        for name in ('predictions.json','M1_predictions.csv','M2_predictions.csv'):
            if sha(z.read(name))!=manifest['prediction_hashes'][name]:raise ValueError('Prediction file digest mismatch')
        preds=json.loads(z.read('predictions.json'))
    rows=evaluate(inputs,gold,preds); a.out.mkdir(parents=True,exist_ok=False)
    for name,data in [('scored',rows),('overall',aggregate(rows,['method'])),('by_type',aggregate(rows,['method','type'])),('by_province',aggregate(rows,['method','province']))]:
        with (a.out/(name+'.csv')).open('x',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(data[0]));w.writeheader();w.writerows(data)
    (a.out/'grading_manifest.json').write_text(json.dumps({'prediction_zip_sha256':sha(pb),'input_sha256':sha(b),'gold_sha256':sha(gb),'execution_lock_sha256':sha(a.prelock.read_bytes()),'grader_sha256':sha(P(__file__).read_bytes()),'metric':lock['primary_metric'],'prediction_count':len(rows)},indent=2),encoding='utf-8')
    print(json.dumps(aggregate(rows,['method']),ensure_ascii=False,indent=2))
if __name__=='__main__':main()
