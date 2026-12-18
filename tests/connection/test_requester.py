# -*- coding: utf-8 -*-
import importlib.util
import sys
import threading
from collections import deque
from unittest import TestCase, mock
from unittest.mock import MagicMock

for _name in ("validators", "tldextract", "pyfiglet", "requests_ntlm"):
    if importlib.util.find_spec(_name) is None:
        sys.modules[_name] = MagicMock()

from lib.connection.requester import Requester, _sanitize_text
from lib.core.data import options


class TestRequestSanitization(TestCase):
    def test_userinfo_and_sensitive_query_are_masked(self):
        raw = "http://user:pass@example.com/path?token=abc123&q=1&key=secret"
        cleaned = _sanitize_text(raw)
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
