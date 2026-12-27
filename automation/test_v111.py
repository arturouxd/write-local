"""v111 TikTok Login Kit flow. All TikTok HTTP is mocked; no secrets."""
import io
import json
import os
import sys
import unittest
from unittest import mock
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import server  # noqa: E402


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


class TikTokLoginKitTest(unittest.TestCase):
    def setUp(self):
        self.env = mock.patch.dict(os.environ, {
            "TIKTOK_CLIENT_KEY": "test-client-key",
            "TIKTOK_CLIENT_SECRET": "test-client-secret",
        })
        self.env.start()

    def tearDown(self):
        self.env.stop()

    def test_login_url_scopes_and_redirect(self):
        url = server.tiktok_login_url("state-123")
        parsed = urlparse(url)
        query = {k: v[0] for k, v in parse_qs(parsed.query).items()}
        self.assertEqual(parsed.netloc, "www.tiktok.com")
        self.assertEqual(query["scope"], "user.info.basic,video.list")
        self.assertEqual(query["redirect_uri"],
                         "https://write-local.onrender.com/tiktok/callback")
        self.assertEqual(query["state"], "state-123")
        self.assertNotIn("video.publish", url)
        self.assertNotIn("video.upload", url)

    def test_missing_client_key_is_not_configured(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertIsNone(server.tiktok_login_url("state-123"))

    def test_state_mismatch_makes_no_requests(self):
        with mock.patch.object(server.urllib.request, "urlopen") as urlopen:
            code, page = server.tiktok_callback(
                {"code": "auth-code", "state": "wrong"}, "expected")
        self.assertEqual(code, 400)
        self.assertIn("security check", page)
        urlopen.assert_not_called()

    def test_callback_success_counts_without_secrets(self):
        responses = [
            {"access_token": "private-access-token", "open_id": "open-1"},
            {"data": {"user": {"display_name": "Local <Creator>"}}},
            {"data": {"videos": [{"id": "1"}, {"id": "2"}]}},
        ]
        requests = []

        def fake_urlopen(request, timeout=30):
            requests.append(request)
            return FakeResponse(json.dumps(responses.pop(0)).encode())

        with mock.patch.object(server.urllib.request, "urlopen", fake_urlopen):
            code, page = server.tiktok_callback(
                {"code": "private-auth-code", "state": "state-123"}, "state-123")
        self.assertEqual(code, 200)
        self.assertIn("Local &lt;Creator&gt;", page)
        self.assertIn("<strong>2</strong>", page)
        for secret in ("private-access-token", "private-auth-code",
                       "test-client-secret", "test-client-key"):
            self.assertNotIn(secret, page)
        self.assertEqual(len(requests), 3)
        token_body = parse_qs(requests[0].data.decode())
        self.assertEqual(token_body["grant_type"], ["authorization_code"])
        self.assertEqual(token_body["redirect_uri"],
                         ["https://write-local.onrender.com/tiktok/callback"])
        self.assertIn("/v2/user/info/", requests[1].full_url)
        self.assertIn("/v2/video/list/", requests[2].full_url)

    def test_callback_error_is_plain_and_secret_free(self):
        with mock.patch.object(server.urllib.request, "urlopen",
                               side_effect=OSError("private detail")):
            code, page = server.tiktok_callback(
                {"code": "private-auth-code", "state": "state-123"}, "state-123")
        self.assertEqual(code, 502)
        self.assertIn("Nothing was posted or stored", page)
        self.assertNotIn("private", page)


if __name__ == "__main__":
    unittest.main()
