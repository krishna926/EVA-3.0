import os
import unittest
from unittest.mock import patch

from app import ai


class FakeResponse:
    def __init__(self, status, body=None, headers=None):
        self.status_code = status
        self._body = body or {}
        self.headers = headers or {}
        self.ok = 200 <= status < 300

    def json(self):
        return self._body


class FakeSession:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = 0

    def post(self, *args, **kwargs):
        self.calls += 1
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


class GeminiErrorHandlingTests(unittest.TestCase):
    def setUp(self):
        self.key_patch = patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"})
        self.key_patch.start()
        self.addCleanup(self.key_patch.stop)

    def test_server_error_retries_then_succeeds(self):
        session = FakeSession([
            FakeResponse(500, {"error": {"message": "temporary internal error"}}),
            FakeResponse(200, {"candidates": [{"content": {"parts": [{"text": "Hello"}]}}]}),
        ])
        with patch.object(ai, "_http_session", return_value=session), patch.object(ai.time, "sleep"):
            data, error = ai._post("test-model", {"contents": []})
        self.assertIsNone(error)
        self.assertEqual(data["candidates"][0]["content"]["parts"][0]["text"], "Hello")
        self.assertEqual(session.calls, 2)

    def test_bad_request_is_not_retried(self):
        session = FakeSession([FakeResponse(400, {"error": {"message": "invalid argument"}})])
        with patch.object(ai, "_http_session", return_value=session), patch.object(ai.time, "sleep") as sleep:
            data, error = ai._post("test-model", {"contents": []})
        self.assertIsNone(data)
        self.assertIn("couldn't process", error)
        self.assertEqual(session.calls, 1)
        sleep.assert_not_called()

    def test_daily_quota_error_is_not_retried(self):
        session = FakeSession([FakeResponse(429, {"error": {"message": "Daily limit exceeded"}})])
        with patch.object(ai, "_http_session", return_value=session), patch.object(ai.time, "sleep") as sleep:
            data, error = ai._post("test-model", {"contents": []})
        self.assertIsNone(data)
        self.assertIn("usage allowance", error)
        self.assertEqual(session.calls, 1)
        sleep.assert_not_called()

    def test_temporary_rate_limit_retries(self):
        session = FakeSession([
            FakeResponse(429, {"error": {"message": "Resource exhausted; try again later"}}),
            FakeResponse(200, {"candidates": [{"content": {"parts": [{"text": "Recovered"}]}}]}),
        ])
        with patch.object(ai, "_http_session", return_value=session), patch.object(ai.time, "sleep"):
            data, error = ai._post("test-model", {"contents": []})
        self.assertIsNone(error)
        self.assertEqual(session.calls, 2)


if __name__ == "__main__":
    unittest.main()
