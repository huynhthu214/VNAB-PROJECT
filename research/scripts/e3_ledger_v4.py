"""Offline ledger verification for the stage1 provider. Never performs network calls."""
import hashlib, json, math, re
from pathlib import Path


def need(ok, msg):
    if not ok:
        raise ValueError(msg)


def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def positive(v):
    return type(v) in (int,float) and math.isfinite(v) and v > 0


def valid_tokens(v):
    return v is None or (type(v) is int and 0 <= v <= 9007199254740991)


def close(a,b):
    return type(a) in (int,float) and math.isfinite(a) and math.isclose(a,b,rel_tol=1e-9,abs_tol=1e-7)


def private(path, root, exists=True):
    p=Path(path).resolve(strict=exists)
    need(p != root and root not in p.parents, 'Private path inside repo')
    return p


QUOTA_KEYS=('billing_tier','quota_rpm','quota_tpm','quota_rpd_remaining','reserve_input_tokens_per_attempt','max_attempts')
MONEY_KEYS=('budget_vnd','reserve_per_attempt_vnd','input_vnd_per_million','output_vnd_per_million')

def config_read(path, root, lock):
    path=private(path,root)
    raw=path.read_bytes()
    need(sha_bytes(raw)==lock['telemetry_config_sha256'],'Telemetry config hash mismatch')
    c=json.loads(raw.decode('utf-8-sig'))
    need(set(c)=={'session_id','ledger_path',*MONEY_KEYS,*QUOTA_KEYS},'Telemetry config keys')
    need(c['session_id']==lock['telemetry_session_id'] and isinstance(c['session_id'],str) and re.fullmatch(r'[A-Za-z0-9._:/-]{1,160}',c['session_id']) is not None,'Session mismatch')
    need(c['billing_tier']==lock['billing_tier']=='free' and all(type(c[k]) in (int,float) and c[k]==0 for k in MONEY_KEYS) and lock['budget_vnd']==0,'Free Tier zero-cost config required')
    need(all(type(c[k]) is int and 0<c[k]<=9007199254740991 for k in QUOTA_KEYS[1:]),'Invalid quota fields')
    need(200<=c['max_attempts']<=min(600,c['quota_rpd_remaining']) and c['reserve_input_tokens_per_attempt']<=c['quota_tpm'],'Insufficient quota or invalid reserve')
    need(lock.get('quota')=={k:c[k] for k in QUOTA_KEYS[1:]},'Quota lock mismatch')
    need(Path(c['ledger_path']).is_absolute(),'Absolute ledger path required')
    return c,private(c['ledger_path'],root)


def snapshot(path, config, config_sha, previous=b''):
    raw=path.read_bytes()
    need(raw.startswith(previous) and raw.endswith(b'\n'),'Ledger truncated, replaced or incomplete')
    events=[json.loads(x) for x in raw.splitlines()]
    need(bool(events),'Empty ledger')
    head=events[0]
    need(head.get('event')=='session_start' and head.get('config_sha256')==config_sha,'Session/config mismatch')
    for k in ('session_id',*MONEY_KEYS,*QUOTA_KEYS):
        need(head.get(k)==config[k],'Ledger header mismatch: '+k)
    need(type(head.get('pid')) is int and head['pid']>0,'Invalid process ID')
    reserved=0.; active=None; attempts=[]; stopped=False; starts=[]; exceeded=False
    for x in events[1:]:
        t=x.get('event')
        need(not stopped,'Events after quota stop')
        need(not exceeded or t=='quota_stop','Missing stop after input reservation exceeded')
        if t in ('quota_stop','attempt_start'):
            now=x.get('monotonic_ms');need(type(now) is int and now>=0 and (not starts or now>=starts[-1]),'Invalid monotonic time')
            recent=sum(now-u<60000 for u in starts)
            reason='input_reservation_exceeded' if exceeded else 'session_attempt_cap' if len(attempts)>=config['max_attempts'] else 'rpm' if recent>=config['quota_rpm'] else 'tpm_reservation' if (recent+1)*config['reserve_input_tokens_per_attempt']>config['quota_tpm'] else None
        if t=='quota_stop':
            need(active is None and x.get('attempts')==len(attempts) and close(x.get('reserved_vnd'),reserved) and reason is not None and x.get('reason')==reason,'Invalid quota stop')
            stopped=True; continue
        if t=='attempt_start':
            need(active is None and x.get('sequence')==len(attempts)+1,'Unexpected attempt start')
            i=x.get('attempt'); wait=x.get('retry_wait_ms')
            need(type(i) is int and 0<=i<=2 and type(wait) in (int,float) and math.isfinite(wait) and wait>=0,'Invalid retry')
            need(reason is None,'Attempt started beyond quota cap'); starts.append(now)
            reserved+=config['reserve_per_attempt_vnd']; need(close(x.get('reserved_vnd'),reserved),'Reservation mismatch')
            active=x; continue
        need(t=='attempt_end' and active is not None and x.get('sequence')==active['sequence'] and x.get('attempt')==active['attempt'],'Unpaired attempt end')
        need(type(x.get('success')) is bool and type(x.get('unknown_usage')) is bool,'Invalid usage flag')
        keys=('input_tokens','output_tokens','thinking_tokens','total_tokens','cached_tokens','tool_prompt_tokens')
        need(all(k in x and valid_tokens(x[k]) for k in keys),'Invalid token counter')
        i,o,h,total,cache,tool=(x[k] for k in keys)
        known=i is not None and o is not None and h is not None and tool in (None,0) and (total is None or total==i+o+h)
        need(x['unknown_usage']==(not known),'Unknown usage mismatch')
        if known:
            est=(i*config['input_vnd_per_million']+(o+h)*config['output_vnd_per_million'])/1e6
            need(close(x.get('estimated_vnd'),est),'Cost mismatch')
            reserved+=est-config['reserve_per_attempt_vnd']
        else: need(x.get('estimated_vnd') is None,'Unknown usage must not have cost')
        need(close(x.get('reserved_vnd'),reserved),'Accumulated cost mismatch')
        attempts.append({'start':active,'end':x}); active=None
        exceeded=i is not None and i>config['reserve_input_tokens_per_attempt']
    need(active is None,'Provider attempt still active'); need(not exceeded or stopped,'Missing quota stop')
    return {'raw':raw,'pid':head['pid'],'attempts':attempts,'reserved_vnd':reserved,'stopped':stopped,'sha256':sha_bytes(raw)}


def reconcile(rec,before,after,config):
    need(after['raw'].startswith(before['raw']) and before['pid']==after['pid'],'Ledger continuity failure')
    delta=after['attempts'][len(before['attempts']):]
    need(not after['stopped'] and after['reserved_vnd']<=config['budget_vnd']+1e-7,'Quota/attempt stop')
    need(rec['success'],'API or transport error')
    model=rec['model']; kind=rec['answer_type']
    need(model in ('rule_based','naive_rag','modular_rag'),'Unexpected model')
    if model=='rule_based' or kind=='structured_lookup': need(not delta,'Unexpected provider invocation')
    if kind=='rag_generated': need(bool(delta),'RAG answer without telemetry')
    if delta:
        need(1<=len(delta)<=3,'Too many SDK invocations')
        for j,p in enumerate(delta):
            need(p['start']['attempt']==j,'Retry sequence mismatch')
            if j==0: need(p['start']['retry_wait_ms']==0,'Initial retry wait mismatch')
            else: need(p['start']['retry_wait_ms']>=delta[j-1]['start']['retry_wait_ms'],'Retry wait decreased')
            if j<len(delta)-1: need(not p['end']['success'] and p['end']['http_status'] in (429,503),'Unexpected retry reason')
        last=delta[-1]['end']; need(last['success'],'Last SDK invocation failed')
        for key in ('input_tokens','output_tokens'):
            need(rec.get(key)==last.get(key),'API/telemetry token mismatch: '+key)
    else:
        need(rec.get('input_tokens') in (None,0) and rec.get('output_tokens') in (None,0),'Token metadata without ledger invocation')
    return {'sdk_invocations':len(delta),'retry_count':max(0,len(delta)-1),'attempt_sequences':[x['end']['sequence'] for x in delta],'usage_unknown_attempts':sum(x['end']['unknown_usage'] for x in delta),'known_estimated_vnd':sum(x['end']['estimated_vnd'] or 0 for x in delta),'known_input_tokens':sum(x['end']['input_tokens'] or 0 for x in delta),'known_output_tokens':sum(x['end']['output_tokens'] or 0 for x in delta),'known_thinking_tokens':sum(x['end']['thinking_tokens'] or 0 for x in delta),'cumulative_reserved_vnd':after['reserved_vnd'],'ledger_sha256':after['sha256']}
