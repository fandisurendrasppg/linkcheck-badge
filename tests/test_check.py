"""Tests for status fetching, proxy URL construction and the run loop."""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import check


class ProxyUrlTests(unittest.TestCase):
    def test_target_is_fully_percent_encoded(self):
        url = check.proxy_url("https://example.com/a b?q=1&r=2")
        self.assertEqual(url, "https://freeproxy.dev/p?url=https%3A%2F%2Fexample.com%2Fa%20b%3Fq%3D1%26r%3D2")

    def test_no_query_semicolon_ambiguity(self):
        # a target that itself contains a ?url= must not be able to break out
        url = check.proxy_url("https://example.com/x?url=https://evil.example/")
        self.assertEqual(url, "https://freeproxy.dev/p?url=https%3A%2F%2Fexample.com%2Fx%3Furl%3Dhttps%3A%2F%2Fevil.example%2F")

    def test_custom_base(self):
        url = check.proxy_url("https://example.com/", base="http://localhost:8080/p")
        self.assertEqual(url, "http://localhost:8080/p?url=https%3A%2F%2Fexample.com%2F")


class FetchStatusTests(unittest.TestCase):
    @staticmethod
    def _response(status):
        resp = mock.Mock()
        resp.__enter__ = mock.Mock(return_value=resp)
        resp.__exit__ = mock.Mock(return_value=False)
        resp.status = status
        return resp

    def test_returns_response_status(self):
        with mock.patch.object(check.urllib.request, "urlopen", return_value=self._response(200)) as up:
            self.assertEqual(check.fetch_status("https://example.com/"), 200)
        up.assert_called_once()

    def test_http_error_returns_its_code(self):
        err = check.urllib.error.HTTPError(
            "https://example.com/", 404, "Not Found", hdrs=None, fp=None
        )
        with mock.patch.object(check.urllib.request, "urlopen", side_effect=err):
            self.assertEqual(check.fetch_status("https://example.com/"), 404)

    def test_url_error_is_none(self):
        with mock.patch.object(
            check.urllib.request, "urlopen", side_effect=check.urllib.error.URLError("no route")
        ):
            self.assertIsNone(check.fetch_status("https://example.invalid/"))

    def test_timeout_is_none(self):
        with mock.patch.object(check.urllib.request, "urlopen", side_effect=TimeoutError()):
            self.assertIsNone(check.fetch_status("https://example.com/"))

    def test_proxy_mode_fetches_through_freeproxy(self):
        with mock.patch.object(check.urllib.request, "urlopen", return_value=self._response(200)) as up:
            status = check.fetch_status("https://example.com/", proxy=True)
        self.assertEqual(status, 200)
        requested = up.call_args[0][0].full_url
        self.assertTrue(requested.startswith("https://freeproxy.dev/p?url="))

    def test_direct_mode_fetches_target_itself(self):
        with mock.patch.object(check.urllib.request, "urlopen", return_value=self._response(200)) as up:
            check.fetch_status("https://example.com/", proxy=False)
        requested = up.call_args[0][0].full_url
        self.assertEqual(requested, "https://example.com/")


class CheckLinksTests(unittest.TestCase):
    def _run(self, statuses):
        links = [
            {"name": "a", "url": "https://a.example/", "expected_status": 200},
            {"name": "b", "url": "https://b.example/", "expected_status": 200},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "badges"
            with mock.patch.object(check, "fetch_status", side_effect=statuses):
                down = check.check_links(links, out)
            contents = {
                name: (out / f"{name}.svg").read_text(encoding="utf-8") for name in ("a", "b")
            }
        return down, contents

    def test_writes_up_and_down_badges(self):
        down, contents = self._run([200, 503])
        self.assertEqual(down, 1)
        self.assertIn(">up</text>", contents["a"])
        self.assertIn(check.GREEN, contents["a"])
        self.assertIn(">down</text>", contents["b"])
        self.assertIn(check.RED, contents["b"])

    def test_status_mismatch_with_expected_counts_as_down(self):
        # host answered 200 but the config expected 301 -> down anyway
        links = [
            {"name": "a", "url": "https://a.example/", "expected_status": 301},
            {"name": "b", "url": "https://b.example/", "expected_status": 200},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "badges"
            with mock.patch.object(check, "fetch_status", side_effect=[200, 200]):
                down = check.check_links(links, out)
                svg_a = (out / "a.svg").read_text(encoding="utf-8")
        self.assertEqual(down, 1)
        self.assertIn(">down</text>", svg_a)

    def test_no_response_counts_as_down(self):
        down, contents = self._run([200, None])
        self.assertEqual(down, 1)
        self.assertIn(">up</text>", contents["a"])
        self.assertIn(">down</text>", contents["b"])

    def test_today_in_labels(self):
        import datetime

        down, contents = self._run([200, 200])
        self.assertEqual(down, 0)
        today = datetime.date.today().isoformat()
        self.assertIn(today, contents["a"])
        self.assertIn(today, contents["b"])


if __name__ == "__main__":
    unittest.main()
