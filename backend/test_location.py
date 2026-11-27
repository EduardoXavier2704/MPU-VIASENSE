import unittest
from pydantic import ValidationError
from fastapi.testclient import TestClient
from .domain import LocationUpdate, apply_location
from .main import create_app


class LocationTests(unittest.TestCase):
    def test_audit_and_conflict(self):
        record={'revision':0,'timestamp_seconds':2,'location':None,'status':'pending'}
        update=LocationUpdate(expected_revision=0,latitude=-8,longitude=-34,
                              justification='TESTE SINTETICO, nao usar em ocorrencias reais')
        result=apply_location(record,update,'test-reviewer')
        self.assertEqual(result['location']['source'],'manual')
        self.assertEqual(result['location_history'][0]['actor'],'test-reviewer')
        self.assertEqual(result['status'],'pending')
        self.assertEqual(record['location'],None)
        with self.assertRaises(ValueError):apply_location(result,update,'test-reviewer')
        with self.assertRaises(ValidationError):LocationUpdate(expected_revision=0,latitude=91,longitude=0,justification='test location')

    def test_location_requires_login(self):
        response=TestClient(create_app('demo')).post('/api/v1/occurrences/test/location',json={})
        self.assertEqual(response.status_code,401)
