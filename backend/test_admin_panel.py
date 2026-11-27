import os
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from .main import create_app
from .repository import DemoRepository


class AdminPanelTests(unittest.TestCase):
    def client(self,role='reviewer'):
        app=create_app('production',DemoRepository());app.state.firebase=object()
        return TestClient(app),{'Authorization':'Bearer TEST_ONLY'}

    def test_new_routes_require_authentication(self):
        client,headers=self.client()
        self.assertEqual(client.post('/api/v1/analysis',content=b'x').status_code,401)
        self.assertEqual(client.get('/api/v1/analysis/missing').status_code,401)
        self.assertEqual(client.post('/api/v1/admin/users',json={}).status_code,401)

    def test_reviewer_cannot_register_or_read_other_jobs(self):
        client,headers=self.client()
        with patch.dict(os.environ,{'VIASENSE_ENABLE_FIREBASE':'true'}),patch(
            'firebase_admin.auth.verify_id_token',return_value={'uid':'reviewer','role':'reviewer'}):
            self.assertEqual(client.post('/api/v1/admin/users',headers=headers,json={}).status_code,403)
            self.assertEqual(client.get('/api/v1/analysis/unknown',headers=headers).status_code,404)
            self.assertEqual(client.post('/api/v1/analysis',headers={**headers,'X-Video-Name':'x.txt'},content=b'x').status_code,422)

    def test_upload_saved_without_original_path_and_worker_queued(self):
        from .analysis_jobs import AnalysisJobs
        import asyncio
        class Request:
            headers={'X-Video-Name':'../../clip.MOV'}
            async def stream(self):yield b'video-test-only'
        with tempfile.TemporaryDirectory() as directory:
            jobs=AnalysisJobs(directory)
            with patch('backend.analysis_jobs.threading.Thread') as thread:
                result=asyncio.run(jobs.submit(Request(),{'uid':'owner'}))
                thread.return_value.start.assert_called_once()
            stored=list((Path(directory)/'videos').iterdir())
            self.assertEqual(len(stored),1)
            self.assertTrue(stored[0].name.startswith('upload_'))
            self.assertEqual(stored[0].read_bytes(),b'video-test-only')
            self.assertEqual(jobs.get(result['id'],{'uid':'owner'})['status'],'running')
            from fastapi import HTTPException
            with self.assertRaises(HTTPException):jobs.get(result['id'],{'uid':'other'})
            jobs.lock.release()
