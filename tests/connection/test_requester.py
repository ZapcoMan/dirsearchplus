# -*- coding: utf-8 -*-
import importlib.util
import sys
import threading
from collections import deque
from unittest import TestCase, mock
from types import SimpleNamespace
from unittest.mock import MagicMock

for _name in ("validators", "tldextract", "pyfiglet", "requests_ntlm"):
    if _name in sys.modules:
        continue
    try:
        _missing = importlib.util.find_spec(_name) is None
    except (ImportError, ValueError):
        _missing = True
    if _missing:
        sys.modules[_name] = MagicMock()

from lib.connection.requester import Requester
from lib.core.data import options
from lib.core.exceptions import RequestException
from lib.utils.common import sanitize_text


class TestRequestSanitization(TestCase):
    def test_userinfo_and_sensitive_query_are_masked(self):
        raw = "http://user:pass@example.com/path?token=abc123&q=1&key=secret"
        cleaned = sanitize_text(raw)
        self.assertNotIn("user:pass", cleaned)
        self.assertNotIn("abc123", cleaned)
        self.assertNotIn("secret", cleaned)
        self.assertIn("token=***", cleaned)
        self.assertIn("q=1", cleaned)


class TestRateLimiter(TestCase):
    def _new_requester(self):
        requester = object.__new__(Requester)
        requester._rate = deque()
        requester._rate_lock = threading.Lock()
        return requester

    def test_increase_rate_does_not_create_timer(self):
        requester = self._new_requester()
        with mock.patch("lib.connection.requester.threading.Timer") as timer:
            requester.increase_rate()
            requester.increase_rate()
            timer.assert_not_called()

    def test_rate_limit_uses_sliding_window(self):
        requester = self._new_requester()
        with mock.patch.dict(options, {"max_rate": 2}):
            self.assertFalse(requester.is_rate_exceeded())
            requester.increase_rate()
            requester.increase_rate()
            self.assertTrue(requester.is_rate_exceeded())

    def test_wait_for_rate_slot_is_atomic(self):
        requester = self._new_requester()
        with mock.patch.dict(options, {"max_rate": 1}):
            requester.wait_for_rate_slot()
            self.assertEqual(len(requester._rate), 1)

    def test_wait_for_rate_slot_times_out(self):
        requester = self._new_requester()
        with mock.patch.dict(options, {"max_rate": 1}):
            requester.wait_for_rate_slot()
            with mock.patch("lib.connection.requester.RATE_LIMIT_WAIT_TIMEOUT", 0.2):
                with self.assertRaises(RequestException):
                    requester.wait_for_rate_slot()


class TestProxyLogSanitization(TestCase):
    def test_proxy_credentials_are_masked_in_logs(self):
        requester = object.__new__(Requester)
        requester._proxy_cred = None
        requester.session = SimpleNamespace(proxies={})
        with mock.patch("lib.connection.requester.logger.debug") as debug:
            requester.set_proxy("http://user:secretpass@proxy.example.com:8080")
            logged = " ".join(str(call.args[0]) for call in debug.call_args_list)
        self.assertNotIn("secretpass", logged)
        self.assertNotIn("user:", logged)
        self.assertEqual(
            requester.session.proxies["http"],
            "http://user:secretpass@proxy.example.com:8080",
        )
