# -*- coding: utf-8 -*-
from unittest import TestCase

from lib.connection.response import Response


class _FakeRawResponse:
    url = "http://example.com/"
    status_code = 200
    headers = {"content-length": "abc"}
    history = []
    encoding = "utf-8"

    def iter_content(self, chunk_size):
        yield b"hello"


class TestResponseLength(TestCase):
    def test_malformed_content_length_falls_back_to_body(self):
        response = Response(_FakeRawResponse())
        self.assertEqual(response.length, 5)
