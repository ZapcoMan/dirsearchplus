# -*- coding: utf-8 -*-
import hashlib
import os
import tempfile
from unittest import TestCase, mock

from lib.utils import integrity


class TestBinaryIntegrity(TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.directory = self._tmp.name
        self.binary = os.path.join(self.directory, "tool.bin")
        with open(self.binary, "wb") as f:
            f.write(b"binary")
        self.digest = hashlib.sha256(b"binary").hexdigest()
        self.sums_file = os.path.join(self.directory, "SHA256SUMS")

    def tearDown(self):
        self._tmp.cleanup()

    def _write_sums(self, content):
        with open(self.sums_file, "w", encoding="utf-8") as f:
            f.write(content)

    def test_missing_sums_file_fails_closed(self):
        with mock.patch.object(integrity, "SUMS_FILE", self.sums_file):
            with mock.patch.dict(os.environ, {integrity.ALLOW_UNVERIFIED_ENV: "0"}):
                self.assertFalse(integrity.verify_binary(self.binary))

    def test_missing_sums_file_can_be_explicitly_allowed(self):
        with mock.patch.object(integrity, "SUMS_FILE", self.sums_file):
            with mock.patch.dict(os.environ, {integrity.ALLOW_UNVERIFIED_ENV: "1"}):
                self.assertTrue(integrity.verify_binary(self.binary))

    def test_matching_hash_passes(self):
        self._write_sums(f"{self.digest}  tool.bin\n")
        with mock.patch.object(integrity, "SUMS_FILE", self.sums_file):
            with mock.patch.dict(os.environ, {integrity.ALLOW_UNVERIFIED_ENV: "0"}):
                self.assertTrue(integrity.verify_binary(self.binary))

    def test_unregistered_binary_fails(self):
        self._write_sums(f"{self.digest}  other.bin\n")
        with mock.patch.object(integrity, "SUMS_FILE", self.sums_file):
            with mock.patch.dict(os.environ, {integrity.ALLOW_UNVERIFIED_ENV: "0"}):
                self.assertFalse(integrity.verify_binary(self.binary))

    def test_hash_mismatch_fails(self):
        self._write_sums(f"{'0' * 64}  tool.bin\n")
        with mock.patch.object(integrity, "SUMS_FILE", self.sums_file):
            with mock.patch.dict(os.environ, {integrity.ALLOW_UNVERIFIED_ENV: "0"}):
                self.assertFalse(integrity.verify_binary(self.binary))
