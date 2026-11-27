"""Testes adicionais de fronteiras sem serviços reais."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from .domain import ImportVideo
from .main import create_app
from .repository import DemoRepository
from .test_mvp import fixture
from .upload_evidence import upload
from .import_video import adapt
from inteligencia_artificial.prepare_training import convert_voc


class BoundaryTests(unittest.TestCase):
    def test_auth_errors_distinguish_service_and_token(self):
        from firebase_admin import auth
        cases = [
            (auth.CertificateFetchError('test', None), 503, 'consultar o Firebase'),
            (auth.ExpiredIdTokenError('test', None), 401, 'Sessão expirada'),
            (auth.InvalidIdTokenError('Token used too early'), 401, 'Relógio'),
        ]
        app=create_app('production',DemoRepository());app.state.firebase=object()
        with patch.dict(os.environ,{'VIASENSE_ENABLE_FIREBASE':'true'}):
            for error,status,message in cases:
                with self.subTest(error=type(error).__name__), patch(
                    'firebase_admin.auth.verify_id_token',side_effect=error
                ):
                    response=TestClient(app).get('/api/v1/me',headers={'Authorization':'Bearer TEST_ONLY'})
                    self.assertEqual(response.status_code,status)
                    self.assertIn(message,response.json()['detail'])

    def test_reviewed_negative_only(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'negative.xml';p.write_text('<annotation><size><width>64</width><height>32</height></size></annotation>')
            with self.assertRaises(ValueError):convert_voc(p,64,32,1)
            self.assertEqual(convert_voc(p,64,32,1,True)[0],[])
    def test_voc_numerical_mapping_and_unknown(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'box.xml';p.write_text('<annotation><size><width>64</width><height>32</height></size><object><name>D40</name><bndbox><xmin>1</xmin><ymin>1</ymin><xmax>32</xmax><ymax>16</ymax></bndbox></object></annotation>')
            self.assertEqual(convert_voc(p,64,32,1)[0],['0 0.25000000 0.25000000 0.50000000 0.50000000'])
            p.write_text(p.read_text().replace('D40','D20'))
            with self.assertRaises(ValueError):convert_voc(p,64,32,1,True)
    def test_upload_requires_explicit_configuration(self):
        with patch.dict(os.environ,{'VIASENSE_ENABLE_FIREBASE':'false'}):
            with self.assertRaises(ValueError):upload('missing.mp4')
    def test_production_claims_checked_with_sdk_stub(self):
        app=create_app('production',DemoRepository());app.state.firebase=object()
        with patch.dict(os.environ,{'VIASENSE_ENABLE_FIREBASE':'true'}), \
             patch('firebase_admin.auth.verify_id_token',return_value={'uid':'test-user','role':'viewer'}) as verify:
            c=TestClient(app);headers={'Authorization':'Bearer TEST_ONLY'}
            self.assertEqual(c.get('/api/v1/me',headers=headers).json()['role'],'viewer')
            self.assertEqual(c.post('/api/v1/videos/import',headers=headers,json=fixture()).status_code,403)
            self.assertTrue(verify.call_args.kwargs['check_revoked'])
    def test_synthetic_json_rejected_as_real(self):
        payload={'summary':{'status':'completed'},'model':{'implementation':'SyntheticFixtureDetector','sha256':None},'source_video':{'id':'DEMO'},'detections':[]}
        with self.assertRaises(ValueError):adapt(payload,'real',[])
        with self.assertRaises(ValueError):adapt(payload,'demo',[])  # relatório incompleto também não é aceito como demo
    def test_large_request_rejected(self):
        c=TestClient(create_app('demo'))
        self.assertEqual(c.post('/api/v1/videos/import',content=b'x'*500001).status_code,413)
        self.assertEqual(c.post('/api/v1/videos/import',content=iter([b'x'*300000,b'x'*300000])).status_code,413)
    def test_actual_saved_stage3_fixture_import(self):
        from inteligencia_artificial import processador_video as video
        from inteligencia_artificial.test_processador_video import create_fixture,SyntheticFixtureDetector
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);source=root/'SYNTHETIC_NO_YOLO.mp4';create_fixture(source)
            with patch.object(video,'RoadDamageDetector',SyntheticFixtureDetector):
                output=video.process_video(source,output_root=root/'output')
            data=adapt(json.loads(output.json.read_text(encoding='utf-8')),'demo',[])
        c=TestClient(create_app('demo'));token=c.post('/api/v1/demo/login').json()['token']
        r=c.post('/api/v1/videos/import',json=data.model_dump(mode='json'),headers={'Authorization':'Bearer '+token})
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.json()['observation_count'],4)
        self.assertEqual(r.json()['candidate_count'],1)


if __name__=='__main__':unittest.main()
