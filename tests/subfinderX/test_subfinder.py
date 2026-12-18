# -*- coding: utf-8 -*-
from unittest import TestCase

from lib.subfinderX.subfinder import get_subfinder_binary_name


class TestSubfinderBinaryName(TestCase):
    def test_windows_uses_exe(self):
        self.assertEqual(get_subfinder_binary_name("win32"), "subfinder-x.exe")
        self.assertEqual(get_subfinder_binary_name("msys"), "subfinder-x.exe")

    def test_non_windows_uses_plain_binary(self):
        self.assertEqual(get_subfinder_binary_name("linux"), "subfinder-x")
        self.assertEqual(get_subfinder_binary_name("darwin"), "subfinder-x")
