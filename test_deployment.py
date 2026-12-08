"""Production routing regression checks with the actual saved API."""
import unittest
from fastapi.testclient import TestClient
from api import app

class ProductionTests(unittest.TestCase):
    def setUp(self):self.client=TestClient(app)
    def test_same_origin_https_requests_work_behind_proxy(self):
        response=self.client.get('/api/model',headers={'Host':'creditlens.example','Origin':'https://creditlens.example'})
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.json()['name'],'CatBoost')
    def test_unrelated_origin_and_origin_paths_are_rejected(self):
        for origin in ['https://other.example','https://creditlens.example/path']:
            with self.subTest(origin=origin):
                self.assertEqual(self.client.get('/api/model',headers={'Host':'creditlens.example','Origin':origin}).status_code,403)
