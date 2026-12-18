# -*- coding: utf-8 -*-
from unittest import TestCase, mock

from lib.connection.response import Response


class _FakeRawResponse:
    url = "http://example.com/"
    status_code = 200
    headers = {"content-length": "abc"}
    history = []
    encoding = "utf-8"

    def iter_content(self, chunk_size):
        yield b"hello"


class _ChunkedRawResponse:
    url = "http://example.com/chunks"
    status_code = 200
    headers = {"content-length": "9"}
    history = []
    encoding = "utf-8"

    def iter_content(self, chunk_size):
        yield b"aaa"
        yield b"bbb"
        yield b"ccc"


class TestResponseLength(TestCase):
    def test_malformed_content_length_falls_back_to_body(self):
        response = Response(_FakeRawResponse())
        self.assertEqual(response.length, 5)

    def test_binary_detection_uses_each_chunk_not_accumulated_body(self):
        with mock.patch("lib.connection.response.is_binary", return_value=False) as detector:
            Response(_ChunkedRawResponse())
        checked = [call.args[0] for call in detector.call_args_list[:3]]
        self.assertEqual(checked, [b"aaa", b"bbb", b"ccc"])
