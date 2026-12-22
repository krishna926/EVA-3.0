import unittest

from fastapi.testclient import TestClient
from app.main import app


class EvaSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def test_health_endpoint(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["app"], "EVA")

    def test_guest_protected_routes_redirect(self):
        for path in (
            "/dashboard", "/chat", "/vision", "/video", "/hearing",
            "/captions", "/write", "/settings", "/profile"
        ):
            with self.subTest(path=path):
                response = self.client.get(path, follow_redirects=False)
                self.assertEqual(response.status_code, 303)
                self.assertEqual(response.headers["location"], "/login")

    def test_registration_and_workspace_templates(self):
        response = self.client.post(
            "/register",
            data={
                "email": "eva-smoke@example.test",
                "name": "EVA Smoke Test",
                "password": "smoke-test-password-123",
            },
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)
        for path in (
            "/dashboard", "/chat", "/vision", "/video", "/hearing",
            "/captions", "/write", "/settings", "/profile"
        ):
            with self.subTest(path=path):
                page = self.client.get(path)
                self.assertEqual(page.status_code, 200)
                self.assertIn(b"<!doctype html>", page.content.lower())

    def test_live_chat_requires_authentication(self):
        guest = TestClient(app)
        response = guest.post("/api/chat", json={"prompt": "hello"})
        self.assertEqual(response.status_code, 401)


if __name__ == "__main__":
    unittest.main()
