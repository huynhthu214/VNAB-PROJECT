"""Synthetic offline tests: no test data, real HTTP, or Docker. Run beside v2 runner."""
import argparse
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import run_e3_test_guarded_v2 as r

ORIGINAL_COLLECT = r.collect

class SafetyTests(unittest.TestCase):
    def run_case(self, scenario):
        with tempfile.TemporaryDirectory() as folder:
            base=Path(folder)
            root=base/'repo'; root.mkdir()
            inp=base/'input.jsonl'; lock=base/'lock.json'; out=base/'out'
            rows=[dict(id=f'synthetic-{i}',group_id=f'g{i}',province='TP. Hồ Chí Minh',question='Synthetic question') for i in range(2)]
            inp.write_text(''.join(json.dumps(x)+'\n' for x in rows)); lock.write_text('{}')
            args=argparse.Namespace(confirm_run=True,input=inp,lock=lock,mode='main',dataset=inp,output=out)
            attempts=[]; ids=[]
            def mock_collect(row, model):
                attempts.append((row,model)); n=len(attempts)
                if n==2 and scenario=='interrupt': raise KeyboardInterrupt
                status=200; lid=100+n
                if n==2:
                    if scenario=='429': status=429; lid=None
                    if scenario=='503': status=503; lid=None
                    if scenario=='transport': status=None; lid=None
                    if scenario=='missing_id': lid=None
                    if scenario=='duplicate_id': lid=101
                if status==200 and lid is not None and lid not in ids: ids.append(lid)
                data={'answer_type':'structured_lookup','qa_log_id':lid,'answer':'MOCK'}
                return ORIGINAL_COLLECT(row,model,lambda u,b:(status,{'success':status==200,'data':data},1.0))
            def snap(watermark=None):
                if watermark is None: return {'database':'done_team_db','count':100,'max_id':100}
                found=ids+[999] if scenario=='extra_log' else ids
                return {'database':'done_team_db','count':100+len(found),'max_id':max([100]+found),'new_ids':found}
            def probe(root,path,lock):
                if scenario=='post_probe_fail' and path.name.startswith('post'): raise ValueError('mock mismatch')
                path.write_text('{}'); return r.dev.sha(path)
            with contextlib.ExitStack() as stack:
                for target, kwargs in [
                    ('pathlib.Path.cwd',dict(return_value=root)),
                    ('urllib.request.urlopen',dict(side_effect=AssertionError('REAL HTTP forbidden'))),
                    ('subprocess.check_output',dict(side_effect=AssertionError('REAL command forbidden'))),
                    ('subprocess.run',dict(side_effect=AssertionError('REAL command forbidden'))),
                    ('time.sleep',dict(return_value=None)),
                    ('run_e3_test_guarded_v2.approved_lock',dict(return_value=({'billing_tier':'free'},{}))),
                    ('run_e3_test_guarded_v2.dev.request',dict(return_value=(200,{'success':True,'data':{'db':'connected'}},0))),
                    ('run_e3_test_guarded_v2.dev.git',dict(return_value='mock')),
                    ('run_e3_test_guarded_v2.probe',dict(side_effect=probe)),
                    ('run_e3_test_guarded_v2.log_snapshot',dict(side_effect=snap)),
                    ('run_e3_test_guarded_v2.collect',dict(side_effect=mock_collect)),
                ]: stack.enter_context(patch(target,**kwargs))
                stack.enter_context(patch.dict(r.COUNTS,{'main':2}))
                stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
                if scenario=='complete': r.run_formal(args)
                else:
                    with self.assertRaises(SystemExit): r.run_formal(args)
            run=next(p for p in out.iterdir() if p.is_dir())
            m=json.loads((run/'manifest.json').read_text())
            expected='complete' if scenario=='complete' else 'invalid_post_verification' if scenario=='post_probe_fail' else 'aborted_not_for_scoring'
            self.assertEqual(m['status'],expected)
            self.assertEqual(len(attempts),6 if scenario in ('complete','extra_log','post_probe_fail') else 2)
            self.assertTrue(run.with_suffix('.zip').is_file())
            self.assertEqual(m['predictions_sha256'],r.dev.sha(run/'predictions.jsonl'))
            if scenario=='extra_log': self.assertEqual(m['logging_verification_error'],'QA_LOG_COUNT_OR_ID_MISMATCH')
            if scenario=='interrupt': self.assertEqual(m['stop_reason'],'OPERATOR_INTERRUPT')
            if scenario in ('429','503','transport'): self.assertEqual(m['stop_reason'],'API_OR_TRANSPORT_ERROR')
            if scenario=='missing_id': self.assertEqual(m['stop_reason'],'MISSING_OR_INVALID_QA_LOG_ID')
            if scenario=='duplicate_id': self.assertEqual(m['stop_reason'],'DUPLICATE_QA_LOG_ID')

for scenario in ('complete','429','503','transport','missing_id','duplicate_id','interrupt','extra_log','post_probe_fail'):
    setattr(SafetyTests,'test_'+scenario,lambda self,s=scenario:self.run_case(s))

if __name__=='__main__':
    unittest.main(verbosity=2)
