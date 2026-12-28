"""v114 TikTok disable_auto_auth. No network, no secrets.

Re-recorded reviewer demo (2026-12-28) skipped the OAuth permission
screen because write.local was already authorized (auto-auth), and
TikTok has no computer-browser path to remove the connected app.
disable_auto_auth=1 forces the permission screen on every login.
"""
import os
import sys
import unittest
from unittest import mock
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import server  # noqa: E402


class TikTokDisableAutoAuthTest(unittest.TestCase):
    def setUp(self):
        self.env = mock.patch.dict(os.environ, {
            "TIKTOK_CLIENT_KEY": "test-client-key",
            "TIKTOK_CLIENT_SECRET": "test-client-secret",
        })
        self.env.start()

    def tearDown(self):
        self.env.stop()

    def test_login_url_disables_auto_auth(self):
        url = server.tiktok_login_url("state-123")
        parsed = urlparse(url)
        query = {k: v[0] for k, v in parse_qs(parsed.query).items()}
        self.assertEqual(parsed.netloc, "www.tiktok.com")
        self.assertEqual(parsed.path, "/v2/auth/authorize/")
        self.assertEqual(query["disable_auto_auth"], "1")

    def test_login_url_unchanged_otherwise(self):
        url = server.tiktok_login_url("state-123")
        query = {k: v[0] for k, v in parse_qs(urlparse(url).query).items()}
        self.assertEqual(query["response_type"], "code")
        self.assertEqual(query["scope"], "user.info.basic,video.list")
        self.assertEqual(query["redirect_uri"],
                         "https://write-local.onrender.com/tiktok/callback")
        self.assertEqual(query["state"], "state-123")
        self.assertNotIn("video.publish", url)
        self.assertNotIn("video.upload", url)

    def test_missing_client_key_still_not_configured(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertIsNone(server.tiktok_login_url("state-123"))


if __name__ == "__main__":
    unittest.main()
