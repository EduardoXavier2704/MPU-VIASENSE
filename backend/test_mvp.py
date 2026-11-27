"""Contratos e integração HTTP demonstrativa; não usa Firebase ou YOLO reais."""
import unittest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from .domain import ImportVideo,consolidate
from .main import create_app


def fixture():
    return {'video_id':'DEMO_TEST','model_sha256':None,'provenance':'demo','timing':'constant_fps',
      'observations':[{'detection_id':str(i),'video_id':'DEMO_TEST','frame_index':i,'timestamp_seconds':i/10,
       'damage_type':'buraco','confidence':.9,'bbox_xyxy':[10,10,50,50]} for i in range(3)],'gps':[]}


class MVPTests(unittest.TestCase):
    def setUp(self):
        self.app=create_app('demo');self.client=TestClient(self.app)
        token=self.client.post('/api/v1/demo/login').json()['token']
        self.headers={'Authorization':'Bearer '+token}
    def post(self,data):return self.client.post('/api/v1/videos/import',json=data,headers=self.headers)
    def test_consolidates_not_unique_damage(self):
        rows=consolidate(ImportVideo(**fixture()));self.assertEqual(len(rows),1)
        self.assertEqual(len(rows[0]['observations']),3)
        self.assertEqual(rows[0]['suggested_risk'],'indeterminado');self.assertIsNone(rows[0]['location'])
    def test_auth_required(self):
        self.assertEqual(self.client.get('/api/v1/occurrences').status_code,401)
    def test_demo_cannot_be_enabled_in_production(self):
        c=TestClient(create_app('production'))
        self.assertEqual(c.post('/api/v1/demo/login').status_code,404)
        self.assertEqual(c.get('/api/v1/occurrences',headers={'Authorization':'Bearer demo'}).status_code,503)
    def test_idempotency_and_conflict(self):
        data=fixture();first=self.post(data);self.assertEqual(first.status_code,200)
        self.assertEqual(self.post(data).json(),first.json())
        data['observations'][0]['confidence']=.8;self.assertEqual(self.post(data).status_code,409)
    def test_review_and_history(self):
        key=self.post(fixture()).json()['occurrence_ids'][0]
        review={'expected_revision':0,'action':'approve','final_risk':'alto','justification':'Revisão humana de teste explícita'}
        r=self.client.post(f'/api/v1/occurrences/{key}/reviews',json=review,headers=self.headers)
        self.assertEqual(r.status_code,200);data=r.json()
        self.assertEqual(data['suggested_risk'],'indeterminado');self.assertEqual(data['final_risk'],'alto')
        self.assertEqual(data['history'][0]['actor'],'demo-reviewer')
        self.assertEqual(self.client.post(f'/api/v1/occurrences/{key}/reviews',json=review,headers=self.headers).status_code,409)
    def test_viewer_cannot_review(self):
        key=self.post(fixture()).json()['occurrence_ids'][0]
        for user in self.app.state.sessions.values():user['role']='viewer'
        self.assertEqual(self.client.post(f'/api/v1/occurrences/{key}/reviews',headers=self.headers,
           json={'expected_revision':0,'action':'reject','final_risk':'leve','justification':'Teste de autorização negada'}).status_code,403)
    def test_filter_and_missing_evidence(self):
        key=self.post(fixture()).json()['occurrence_ids'][0]
        self.assertEqual(self.client.get('/api/v1/occurrences?status=approved',headers=self.headers).json()['items'],[])
        self.assertIsNone(self.client.get(f'/api/v1/occurrences/{key}/evidence',headers=self.headers).json()['url'])
    def test_bad_class_gps_and_vfr(self):
        for kind in ('class','gps','vfr','real'):
            data=fixture()
            if kind=='class':data['observations'][0]['damage_type']='other'
            if kind=='gps':data['gps']=[{'latitude':100,'longitude':0,'timestamp_seconds':0,'source':'test'}]
            if kind=='vfr':data['timing']='variable_fps'
            if kind=='real':data['provenance']='real'
            with self.subTest(kind=kind):self.assertEqual(self.post(data).status_code,422)
    def test_gps_only_when_near_and_explicit_test(self):
        data=fixture();data['gps']=[{'latitude':0,'longitude':0,'timestamp_seconds':0,'source':'test'}]
        record=consolidate(ImportVideo(**data))[0];self.assertEqual(record['location']['source'],'test')
        data['gps'][0]['timestamp_seconds']=100
        self.assertIsNone(consolidate(ImportVideo(**data))[0]['location'])
    def test_static_frontend_and_config(self):
        self.assertEqual(self.client.get('/').status_code,200)
        self.assertIn('DEMONSTRAÇÃO',self.client.get('/js/app.js').text)
        self.assertEqual(self.client.get('/api/v1/config').json()['mode'],'demo')


if __name__=='__main__':unittest.main()
