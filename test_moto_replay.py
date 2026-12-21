"""Moto orchestration checks with no process, container, or network activity."""
from contextlib import redirect_stderr
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from di_text import Rejected
import moto_replay
import starter

ENDPOINT = "http://127.0.0.1:56147"


class ReplayChecks(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(TemporaryDirectory())
        self.base = Path(tmp)
        self.enterContext(patch.object(starter, "BASE", self.base))
        self.pod = self.enterContext(patch.object(starter, "pod", return_value=""))
        self.server = self.enterContext(patch.object(moto_replay, "standalone"))
        self.enterContext(patch.object(moto_replay, "version", return_value="5.2.7"))

    def cli_failure(self, name):
        with patch.object(sys, "argv", ["moto_replay.py", name, "--endpoint", ENDPOINT]), \
                redirect_stderr(io.StringIO()) as err:
            self.assertEqual(moto_replay.main(), 1)
        result = json.loads(err.getvalue())
        self.assertEqual(result["status"], "failed")
        return result["reason"]

    def test_project_validation_and_collisions_precede_moto(self):
        self.assertEqual(self.cli_failure("INVALID"), "invalid project")
        starter.project("used").mkdir(parents=True)
        self.assertEqual(self.cli_failure("used"), "project already exists")
        self.pod.assert_not_called()
        for index in range(3):
            self.pod.side_effect = [""] * index + ["taken"]
            self.assertEqual(self.cli_failure("trial"), "project already exists")
            token = self.pod.call_args.args[-1]
            self.assertEqual(token, "name=^di14trial[-_]" if index < 2 else
                             "label=com.docker.compose.project=di14trial")
        self.server.assert_not_called()

    def test_known_diagnostics_only(self):
        for exc, reason in ((Rejected("expected linux/amd64 images"), "expected linux/amd64 images"),
                            (Rejected("unexpected private text"), "Rejected"),
                            (RuntimeError("unexpected private text"), "RuntimeError")):
            self.pod.side_effect = exc
            self.assertEqual(self.cli_failure("trial"), reason)

    def test_stop_failure_preserves_primary_or_prevents_success(self):
        self.enterContext(patch.object(moto_replay, "materialize"))
        self.enterContext(patch.object(starter, "initialize"))
        with patch.object(starter, "lifecycle", side_effect=OSError("stop failed")) as stop:
            with self.assertRaisesRegex(RuntimeError, "primary"):
                with moto_replay.running_project("trial", None, None, None):
                    raise RuntimeError("primary")
            with self.assertRaisesRegex(OSError, "stop failed"):
                with moto_replay.running_project("trial", None, None, None):
                    pass
        self.assertEqual(stop.call_count, 2)
        stop.assert_called_with("trial", "stop")

    def test_failed_init_never_stops_another_project(self):
        self.enterContext(patch.object(moto_replay, "materialize"))
        with patch.object(starter, "initialize", side_effect=Rejected("project already exists")), \
                patch.object(starter, "lifecycle") as stop, self.assertRaises(Rejected):
            with moto_replay.running_project("trial", None, None, None):
                self.fail("project must not start")
        stop.assert_not_called()
