"""Loopback and source-pin contracts. Opt in to real local Moto with DI_MOTO_INTEGRATION=1."""
from contextlib import ExitStack
from hashlib import sha256
import os
import socket
import subprocess
import unittest
from unittest.mock import patch

from moto_local import LocalError, Store, port, server_env, standalone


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

    def test_child_preserves_tmpdir_without_inheriting_aws_profile(self):
        with patch.object(os, "environ", {"TMPDIR": "/tmp/private", "AWS_PROFILE": "ambient"}):
            env = server_env()
        self.assertEqual(env["TMPDIR"], "/tmp/private")
        self.assertNotIn("AWS_PROFILE", env)

    def test_startup_timeout_kills_direct_child_without_waiting_on_a_pipe(self):
        with patch("moto_local.subprocess.Popen") as launch, \
                patch("moto_local.time.monotonic", side_effect=(0, 31)):
            child = launch.return_value.__enter__.return_value
            child.poll.return_value = None
            with self.assertRaisesRegex(LocalError, "moto_start_failed"), standalone(ENDPOINT):
                self.fail("unverified child")
            self.assertEqual(launch.call_args.kwargs["stdout"], subprocess.DEVNULL)
            child.stdin.close.assert_called_once()
            child.kill.assert_called_once()
            child.wait.assert_not_called()


@unittest.skipUnless(os.environ.get("DI_MOTO_INTEGRATION") == "1", "opt-in local Moto checks")
class StandaloneTests(unittest.TestCase):
    def test_occupied_listeners_are_never_probed(self):
        from http.server import BaseHTTPRequestHandler, HTTPServer

        for host in ("0.0.0.0", "127.0.0.1"):
            for reuse in (False, True):
                with self.subTest(host=host, reuse=reuse), ExitStack() as stack:
                    if reuse:
                        http = stack.enter_context(HTTPServer((host, 0), BaseHTTPRequestHandler))
                        occupied = http.socket
                    else:
                        occupied = stack.enter_context(socket.socket())
                        occupied.bind((host, 0))
                        occupied.listen(1)
                    endpoint = f"http://127.0.0.1:{occupied.getsockname()[1]}"
                    with self.assertRaisesRegex(LocalError, "moto_start_failed"), standalone(endpoint):
                        self.fail("occupied port reported ready")
                    occupied.setblocking(False)
                    with self.assertRaises(BlockingIOError):
                        occupied.accept()

    def test_failed_body_then_same_port_restart_with_real_objects(self):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            endpoint = f"http://127.0.0.1:{sock.getsockname()[1]}"
        with self.assertRaisesRegex(RuntimeError, "interrupted"), standalone(endpoint):
            Store(endpoint, BUCKET).create()
            raise RuntimeError("interrupted")
        with standalone(endpoint):
            store = Store(endpoint, BUCKET)
            store.create()
            version = store.put(KEY, RAW)
            self.assertEqual(store.get(KEY, version, DIGEST), RAW)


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
