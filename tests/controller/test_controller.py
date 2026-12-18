# -*- coding: utf-8 -*-
import importlib.util
import os
import sys
import tempfile
from unittest import TestCase, mock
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

from lib.controller import controller as controller_module
from lib.core.data import options


class _StubRequester:
    def __init__(self):
        self.auth = None
        self.url = None

    def set_auth(self, auth_type, credential):
        self.auth = (auth_type, credential)

    def set_url(self, url):
        self.url = url


class TestControllerTargetParsing(TestCase):
    def test_credential_with_at_is_parsed_correctly(self):
        controller = object.__new__(controller_module.Controller)
        requester = _StubRequester()
        controller.requester = requester

        with mock.patch.dict(options, {"ip": False, "scheme": "http"}):
            controller.set_target("http://user:p@ss@example.com:8080/")

        self.assertEqual(requester.auth, ("basic", "user:p@ss"))
        self.assertEqual(controller.url, "http://example.com:8080/")
        self.assertEqual(requester.url, "http://example.com:8080/")

    def test_report_path_excludes_url_credentials(self):
        with tempfile.TemporaryDirectory() as tmp:
            controller = object.__new__(controller_module.Controller)
            controller.targets = ["http://user:p@ss@example.com/"]
            controller.report_path = tmp

            with mock.patch.object(controller_module, "SCRIPT_PATH", tmp):
                with mock.patch.dict(
                    options,
                    {"autosave_report": True, "output_file": "", "output_format": "txt"},
                ):
                    with mock.patch.object(controller_module.time, "strftime", return_value="000000"):
                        controller.setup_reports()

            with open(os.path.join(tmp, "dir_file_path.txt"), encoding="utf-8") as f:
                output_file = f.read()

            self.assertNotIn("p@ss", output_file)
            self.assertNotIn("user", output_file)
            self.assertIn("example.com", output_file)
