"""v113 TikTok demo fix. All TikTok HTTP is mocked; no secrets.

Reviewer rejection (2026-12-28): demo must start at the submitted
Website URL, click the TikTok Login entry, complete OAuth, and show
user.info.basic + video.list data inside the product UI — not switch
to a pre-opened callback tab.
"""
import io
import json
import os
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import server  # noqa: E402


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


def run_callback(videos, display_name="write.local"):
    responses = [
        {"access_token": "private-access-token", "open_id": "open-1"},
        {"data": {"user": {"display_name": display_name}}},
        {"data": {"videos": videos}},
    ]

    def fake_urlopen(request, timeout=30):
        return FakeResponse(json.dumps(responses.pop(0)).encode())

    with mock.patch.dict(os.environ, {
            "TIKTOK_CLIENT_KEY": "test-client-key",
            "TIKTOK_CLIENT_SECRET": "test-client-secret"}), \
            mock.patch.object(server.urllib.request, "urlopen", fake_urlopen):
        return server.tiktok_callback(
            {"code": "private-auth-code", "state": "state-123"}, "state-123")


class TikTokDemoFixTest(unittest.TestCase):
    def test_homepage_has_tiktok_login_entry(self):
        for name in ("index.html", "preview.html"):
            page = open(os.path.join(ROOT, name), encoding="utf-8").read()
            self.assertIn(
                'href="https://write-local.onrender.com/tiktok/login"', page)
            self.assertIn(">TikTok Login</a>", page)

    def test_index_equals_preview(self):
        index = open(os.path.join(ROOT, "index.html"), "rb").read()
        preview = open(os.path.join(ROOT, "preview.html"), "rb").read()
        self.assertEqual(index, preview)

    def test_callback_shows_account_and_video_metadata(self):
        code, page = run_callback([
            {"id": "1", "title": "Hola <Cuenca>", "duration": 31,
             "share_url": "https://www.tiktok.com/@write.local/video/1"},
            {"id": "2", "title": "", "video_description": "Second clip",
             "share_url": "javascript:alert(1)"},
        ])
        self.assertEqual(code, 200)
        self.assertIn("user.info.basic", page)
        self.assertIn("<strong>write.local</strong>", page)
        self.assertIn("video.list", page)
        self.assertIn("<strong>2</strong>", page)
        self.assertIn("Hola &lt;Cuenca&gt;", page)
        self.assertIn("Second clip", page)
        self.assertIn("https://www.tiktok.com/@write.local/video/1", page)
        self.assertNotIn("javascript:", page)
        self.assertIn("Return to Write Local homepage", page)
        self.assertIn('href="https://arturouxd.github.io/write-local/"', page)
        for secret in ("private-access-token", "private-auth-code",
                       "test-client-secret", "test-client-key"):
            self.assertNotIn(secret, page)

    def test_callback_zero_videos_is_explicit(self):
        code, page = run_callback([])
        self.assertEqual(code, 200)
        self.assertIn("<strong>0</strong>", page)
        self.assertIn("No recent videos were returned", page)
        self.assertIn("Return to Write Local homepage", page)


if __name__ == "__main__":
    unittest.main()
