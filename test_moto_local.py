"""Loopback and source-pin contracts. No Moto, SDK or network is needed."""
from hashlib import sha256
import os
import unittest
from unittest.mock import patch

from moto_local import LocalError, Store, port, server_env


ENDPOINT = "http://127.0.0.1:56147"
BUCKET = "di-briar-1234"
KEY = "stage-calls.pdf"
VERSION = "3915002c-50c2-4313-b8b5-607e05aa1c62"
OTHER = "4a578880-6c7b-4457-9497-d0bdde0f9357"
RAW = b"synthetic revision one\n"
DIGEST = sha256(RAW).hexdigest()


class LoopbackTests(unittest.TestCase):
    def test_only_canonical_local_http_and_unprivileged_port(self):
        for value in (1024, 56147, 65535):
            self.assertEqual(port(f"http://127.0.0.1:{value}"), value)
        bad = ["", "http://127.0.0.1", "https://127.0.0.1:56147",
               "http://localhost:56147", "http://example.invalid:56147",
               "http://user@127.0.0.1:56147", "http://127.0.0.1:1023",
               "http://127.0.0.1:65536", "http://127.0.0.1:01024",
               "http://127.0.0.1:\uff11\uff10\uff12\uff14"]
        for endpoint in bad + [ENDPOINT + suffix for suffix in ("/", "?a", "#a", "\n")]:
            with self.subTest(endpoint=endpoint), self.assertRaises(LocalError):
                port(endpoint)

    def test_child_ignores_ambient_settings(self):
        ambient = dict.fromkeys(("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_PROFILE",
                                "AWS_SHARED_CREDENTIALS_FILE", "AWS_CONFIG_FILE", "AWS_SESSION_TOKEN",
                                "AWS_ENDPOINT_URL", "HTTP_PROXY", "https_proxy"), "synthetic-parent")
        with patch.object(os, "environ", ambient):
            env = server_env()
        self.assertNotIn("synthetic-parent", env.values())
        self.assertTrue(env["AWS_ACCESS_KEY_ID"] and env["AWS_SECRET_ACCESS_KEY"])
        self.assertEqual(env["AWS_EC2_METADATA_DISABLED"].lower(), "true")
        for name in ("AWS_SHARED_CREDENTIALS_FILE", "AWS_CONFIG_FILE"):
            self.assertEqual(env[name], os.devnull)


class ObjectPinTests(unittest.TestCase):
    def setUp(self):
        self.request = self.enterContext(patch.object(Store, "_request"))
        self.store = Store(ENDPOINT, BUCKET)

    def test_upload_requires_a_version_id(self):
        self.request.return_value = (VERSION, b"")
        self.assertEqual(self.store.put(KEY, RAW), VERSION)
        for version in (None, "", "null"):
            self.request.return_value = (version, b"")
            with self.subTest(version=version), self.assertRaises(LocalError):
                self.store.put(KEY, RAW)

    def test_missing_pin_never_issues_a_get(self):
        for version in (None, "", "null"):
            with self.subTest(version=version), self.assertRaises(LocalError):
                self.store.get(KEY, version, DIGEST)
        self.request.assert_not_called()

    def test_get_requires_both_version_and_original_bytes_without_fallback(self):
        path = f"/{BUCKET}/{KEY}?versionId={VERSION}"
        self.request.return_value = (VERSION, RAW)
        self.assertEqual(self.store.get(KEY, VERSION, DIGEST), RAW)
        self.request.assert_called_once_with("GET", path)
        for observed, data in ((None, RAW), (OTHER, RAW), (VERSION, b"synthetic revision two\n")):
            self.request.reset_mock()
            self.request.return_value = (observed, data)
            with self.subTest(observed=observed), self.assertRaises(LocalError):
                self.store.get(KEY, VERSION, DIGEST)
            self.request.assert_called_once_with("GET", path)
