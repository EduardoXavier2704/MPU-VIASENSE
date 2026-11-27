"""Relatório original Etapa 3 → API → candidatos → revisão, sem YOLO real."""
from copy import deepcopy
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from .main import create_app
from .repository import DemoRepository
from .stage3_import import adapt_report
from inteligencia_artificial import processador_video as video
from inteligencia_artificial.test_processador_video import create_fixture,SyntheticFixtureDetector


class Stage3ImportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        root=Path(cls.temp.name);source=root/'SYNTHETIC_NO_YOLO.mp4';create_fixture(source)
        with patch.object(video,'RoadDamageDetector',SyntheticFixtureDetector):
            result=video.process_video(source,output_root=root/'results')
        cls.report=json.loads(result.json.read_text(encoding='utf-8'))
    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()
    def setUp(self):
        self.app=create_app('demo');self.client=TestClient(self.app)
        self.headers={'Authorization':'Bearer '+self.client.post('/api/v1/demo/login').json()['token']}
    def post(self,report=None,**extra):
        return self.client.post('/api/v1/videos/import-stage3',headers=self.headers,
            json={'report':report if report is not None else self.report,'test_mode':True,'confirm_constant_fps':True,**extra})
    def test_original_report_creates_one_pending_candidate(self):
        response=self.post();self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(response.json()['observation_count'],4)
        self.assertEqual(response.json()['candidate_count'],1)
        rows=self.client.get('/api/v1/occurrences?dataset=test',headers=self.headers).json()['items']
        self.assertEqual(rows[0]['status'],'pending');self.assertEqual(rows[0]['provenance'],'demo')
        self.assertIsNone(rows[0]['location']);self.assertIsNone(rows[0]['evidence_object'])
        self.assertEqual(rows[0]['source_video_name'],self.report['source_video']['name'])
        self.assertEqual(rows[0]['timestamp_seconds'],0)
    def test_duplicate_does_not_reset_review(self):
        key=self.post().json()['occurrence_ids'][0]
        decision={'expected_revision':0,'action':'approve','final_risk':'indeterminado',
                  'justification':'Teste sintético do fluxo de revisão humana'}
        self.assertEqual(self.client.post(f'/api/v1/occurrences/{key}/reviews?dataset=test',
            headers=self.headers,json=decision).status_code,200)
        again=self.post();self.assertEqual(again.json()['occurrence_ids'],[key])
        report=deepcopy(self.report);report['detections'].reverse()
        self.assertEqual(self.post(report).status_code,200)
        record=self.client.get(f'/api/v1/occurrences/{key}?dataset=test',headers=self.headers).json()
        self.assertEqual(record['revision'],1);self.assertEqual(record['status'],'approved')
        self.assertEqual(len(record['history']),1)
    def test_changed_content_conflicts_without_overwrite(self):
        self.assertEqual(self.post().status_code,200)
        report=deepcopy(self.report);report['detections'][0]['confidence']=.8
        self.assertEqual(self.post(report).status_code,409)
    def test_fixture_never_imported_as_real(self):
        self.assertEqual(self.post(test_mode=False).status_code,422)
    def test_cfr_confirmation_required(self):
        self.assertEqual(self.post(confirm_constant_fps=False).status_code,422)
    def test_report_validation_errors(self):
        def change(path,value):
            report=deepcopy(self.report);item=report
            for key in path[:-1]:item=item[key]
            item[path[-1]]=value
            return report
        cases=[change(['schema_version'],2),change(['summary','status'],'partial'),
            change(['summary','detection_observations'],99),change(['detections',0,'class_id'],2),
            change(['detections',0,'frame_index'],999),change(['detections',0,'bbox_xyxy'],[0,0,9999,99]),
            change(['detections',0,'timestamp_seconds'],50),change(['detections',0,'video_id'],'WRONG'),
            change(['source_video','fps'],0),change(['model','classes'],['person']),
            change(['summary','observations_by_class'],{}),change(['detections'],[{}])]
        for report in cases:
            with self.subTest(report=report):self.assertEqual(self.post(report).status_code,422)
        self.assertEqual(self.client.get('/api/v1/occurrences',headers=self.headers).json()['items'],[])
    def test_missing_fields_and_nan_rejected(self):
        report=deepcopy(self.report);del report['source_video']
        with self.assertRaises(ValueError):adapt_report(report,'demo')
        report=deepcopy(self.report);report['detections'][0]['confidence']=float('nan')
        with self.assertRaises(ValueError):adapt_report(report,'demo')
    def test_duplicate_observation_id_rejected(self):
        report=deepcopy(self.report);report['detections'][1]['detection_id']=report['detections'][0]['detection_id']
        self.assertEqual(self.post(report).status_code,422)
    def test_production_test_namespace_is_separate_and_authorized(self):
        real,tests=DemoRepository(),DemoRepository()
        app=create_app('production',real,test_repository=tests);app.state.firebase=object()
        with patch.dict(os.environ,{'VIASENSE_ENABLE_FIREBASE':'true'}),patch('firebase_admin.auth.verify_id_token',
                return_value={'uid':'TEST_ONLY','role':'reviewer'}):
            client=TestClient(app);headers={'Authorization':'Bearer TEST_ONLY'}
            body={'report':self.report,'test_mode':True,'confirm_constant_fps':True}
            response=client.post('/api/v1/videos/import-stage3',headers=headers,json=body)
            self.assertEqual(response.status_code,200,response.text)
            self.assertEqual(real.list(),[]);self.assertEqual(len(tests.list()),1)
            self.assertEqual(client.get('/api/v1/occurrences',headers=headers).json()['items'],[])
            self.assertEqual(len(client.get('/api/v1/occurrences?dataset=test',headers=headers).json()['items']),1)
    def test_viewer_and_anonymous_cannot_import(self):
        self.assertEqual(self.client.post('/api/v1/videos/import-stage3',json={}).status_code,401)
        for user in self.app.state.sessions.values():user['role']='viewer'
        self.assertEqual(self.post().status_code,403)


if __name__=='__main__':unittest.main()
