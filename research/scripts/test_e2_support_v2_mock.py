"""Offline mock checks only; no actual test, model or API. Run from repo root."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import zipfile
import e2_test_support_v2 as e
import sys
sys.path.insert(0,str(e.HANDOFF))


def fake_rows():
    return [dict(id=f'synthetic-{i}',group_id=f'g{i}',province='P',type='T1' if i<23 else 'T7',
        source_doc='synthetic',article_clause='1',question=f'Synthetic question {i}?',
        context=f'có tên gọi là xã A{i}.') for i in range(29)]


class Mock(unittest.TestCase):
    def setUp(self):
        self.rows=fake_rows()
        self.c0=e.c0_predictions(self.rows)
        self.models=[dict(p,method=m,prediction=p['prediction']+'.') for m in ('M1','M2') for p in self.c0]
        self.gold=[dict(id=r['id'],answers=dict(text=[p['prediction']],answer_start=[r['context'].index(p['prediction'])]))
                   for r,p in zip(self.rows,self.c0)]

    def test_complete(self):
        e.verify_rows(self.rows,[])
        scored=e.score_all(self.rows,self.gold,self.models,self.c0)
        self.assertEqual(len(scored),87)
        self.assertEqual({(r['method'],r['strict_em_percent'],r['normalized_em_percent']) for r in e.aggregate(scored,['method'])},
                         {('C0',100,100),('M1',0,100),('M2',0,100)})
    def test_question_not_used(self):
        changed=[dict(r,question='Different') for r in self.rows]
        self.assertEqual([p['prediction'] for p in e.c0_predictions(changed)],[p['prediction'] for p in self.c0])
    def test_missing_pair(self):
        with self.assertRaises(ValueError): e.score_all(self.rows,self.gold,self.models[:-1],self.c0)
    def test_duplicate_pair(self):
        with self.assertRaises(ValueError): e.score_all(self.rows,self.gold,self.models+[self.models[0]],self.c0)
    def test_bad_span(self):
        g=copy.deepcopy(self.gold);g[0]['answers']['answer_start']=[0]
        with self.assertRaises(ValueError): e.score_all(self.rows,g,self.models,self.c0)
    def test_empty_gold(self):
        g=copy.deepcopy(self.gold);g[0]['answers']={'text':[],'answer_start':[]}
        with self.assertRaises(ValueError): e.score_all(self.rows,g,self.models,self.c0)
    def test_gold_in_input(self):
        rows=copy.deepcopy(self.rows);rows[0]['answers']={}
        with self.assertRaises(ValueError): e.verify_rows(rows,[])
    def test_overlap(self):
        for k in ('id','group_id','question','context'):
            row=dict(self.rows[0]); row.update({f:'different' for f in ('id','group_id','question','context') if f!=k})
            with self.assertRaises(ValueError): e.verify_rows(self.rows,[row])
    def test_duplicate_id(self):
        rows=copy.deepcopy(self.rows);rows[1]['id']=rows[0]['id']
        with self.assertRaises(ValueError): e.verify_rows(rows,[])
    def test_wrong_type_count(self):
        rows=copy.deepcopy(self.rows);rows[0]['type']='T7'
        with self.assertRaises(ValueError): e.verify_rows(rows,[])
    def test_metadata(self):
        pred=copy.deepcopy(self.c0);pred[0]['question']='changed'
        with self.assertRaises(ValueError): e.score_all(self.rows,self.gold,self.models,pred)
    def test_missing_approval(self):
        with self.assertRaises(ValueError): e.method_check(e.load(e.ROOT/'research/reports/E2/E2_method_lock_template_v2.json'))
    def test_private_path(self):
        with self.assertRaises(ValueError): e.private(e.ROOT/'gold.jsonl')
    def test_model_zip(self):
        lock=e.load(e.ROOT/'research/reports/E2/E2_method_lock_template_v2.json'); lock['input_sha256']='a'*64
        lock_sha='b'*64
        m={'mode':'test_predict','test_loaded':True,'gold_test_loaded':False,'execution_lock_sha256':lock_sha,
           'input_sha256':lock['input_sha256'],'locked_manifest_sha256':lock['checkpoint_manifest_sha256'],
           'dev_zip_sha256':lock['dev_zip_sha256'],'samples':29,'predictions':58,'types':e.TYPES,
           'qa_settings':lock['config']['qa_settings'],'model_artifacts':lock['checkpoint_artifacts'],
           'metric_normalization':lock['primary_metric'],'seed':lock['config']['seed']}
        files={'predictions.json':e.encoded(self.models),'M1_predictions.csv':b'mock','M2_predictions.csv':b'mock'}
        m['prediction_hashes']={k:e.sha(v) for k,v in files.items()}
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'model.zip'
            with zipfile.ZipFile(path,'w') as z:
                for k,v in files.items():z.writestr(k,v)
                z.writestr('prediction_manifest.json',e.encoded(m))
            self.assertEqual(e.read_model_zip(path,lock,lock_sha),self.models)
            with self.assertRaises(ValueError):e.read_model_zip(path,lock,'c'*64)
    def test_no_marker(self):
        self.assertEqual(e.c0_predictions([dict(self.rows[0],context='no marker')])[0]['prediction'],'')

if __name__=='__main__':unittest.main(verbosity=2)
