# -*- coding: utf-8 -*-
import threading
from unittest import TestCase
from unittest.mock import patch

from lib.core.fuzzer import Fuzzer


class _CountingRequester:
    def __init__(self):
        self.calls = []
        self._lock = threading.Lock()

    def request(self, path):
        with self._lock:
            self.calls.append(path)
        return object()


class TestFuzzerDeduplication(TestCase):
    def test_same_path_is_scanned_once_under_concurrency(self):
        requester = _CountingRequester()
        fuzzer = Fuzzer(requester, dictionary=None, match_callbacks=[])

        def run():
            fuzzer.scan("admin", [])

        with patch.object(Fuzzer, "is_excluded", return_value=False):
            threads = [threading.Thread(target=run) for _ in range(20)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()

        self.assertEqual(requester.calls, ["admin"])

    def test_first_callback_exception_is_preserved(self):
        calls = []

        def first(_response):
            calls.append("first")
            raise ValueError("first error")

        def second(_response):
            calls.append("second")
            raise RuntimeError("second error")

        fuzzer = Fuzzer(
            _CountingRequester(),
            dictionary=None,
            match_callbacks=[first, second],
        )
        with patch.object(Fuzzer, "is_excluded", return_value=False):
            fuzzer.scan("admin", [])

        self.assertEqual(calls, ["first", "second"])
        self.assertIsInstance(fuzzer.exc, ValueError)
        self.assertEqual(str(fuzzer.exc), "first error")
