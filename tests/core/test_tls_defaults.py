# -*- coding: utf-8 -*-
import importlib
import os
from unittest import TestCase

from lib.core import settings

_ENV_KEYS = ("DIRSEARCHPLUS_INSECURE", "DIRSEARCHPLUS_VERIFY_TLS")


class TestTLSDefaults(TestCase):
    def setUp(self):
        self._saved_env = {key: os.environ.get(key) for key in _ENV_KEYS}

    def tearDown(self):
        for key in _ENV_KEYS:
            value = self._saved_env[key]
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        importlib.reload(settings)

    def _reload_with(self, **env):
        for key in _ENV_KEYS:
            os.environ.pop(key, None)
        os.environ.update(env)
        importlib.reload(settings)
        return settings.VERIFY_TLS

    def test_default_is_verify_enabled(self):
        self.assertTrue(self._reload_with())

    def test_insecure_env_disables_verify(self):
        self.assertFalse(self._reload_with(DIRSEARCHPLUS_INSECURE="1"))

    def test_verify_tls_zero_disables_verify(self):
        self.assertFalse(self._reload_with(DIRSEARCHPLUS_VERIFY_TLS="0"))

    def test_insecure_env_wins_over_verify_tls_one(self):
        self.assertFalse(
            self._reload_with(
                DIRSEARCHPLUS_INSECURE="1",
                DIRSEARCHPLUS_VERIFY_TLS="1",
            )
        )
