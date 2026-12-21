"""Synthetic launcher checks for staging, ownership, readiness and diagnostics."""
from contextlib import redirect_stderr
import io
import json
import os
from pathlib import Path
import shutil
from subprocess import CompletedProcess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from di_text import digest, Rejected
import starter

PACK = starter.BASE / "examples/briar"


class LaunchTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory(dir=starter.BASE)
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.root = self.base / "out/di14fresh"
        self.source = self.base / "source"
        shutil.copytree(PACK, self.source)
        self.enterContext(patch.object(starter, "BASE", self.base))
        for folder, names in ((".models", starter.MODELS), ("portable", ("ident.conf", "hba.conf"))):
            (self.base / folder).mkdir()
            for name in names:
                (self.base / folder / name).write_bytes(name.encode())
        self.enterContext(patch.dict(starter.FILES, {
            name: ("unused", digest(name.encode())) for name in starter.MODELS}))
        self.enterContext(patch.object(starter, "image_set", return_value={
            "pipeline": "a" * 64, "query": "b" * 64}))
        self.pod = self.enterContext(patch.object(starter, "pod", return_value=""))

    def initialize(self):
        return starter.initialize("fresh", self.source)

    def test_invalid_source_precedes_project_and_engine(self):
        (self.source / "sources/prop-care.md").write_bytes(b"truncated")
        with self.assertRaisesRegex(Rejected, "original digest"):
            self.initialize()
        self.pod.assert_not_called()
        self.assertFalse(self.root.exists())

    def test_name_and_project_collisions_precede_compose(self):
        for index in range(3):
            self.pod.reset_mock()
            self.pod.side_effect = [""] * index + ["existing"]
            with self.assertRaisesRegex(Rejected, "already exists"):
                self.initialize()
            token = self.pod.call_args.args[-1]
            self.assertEqual(token, "name=^di14fresh[-_]" if index < 2 else
                             "label=com.docker.compose.project=di14fresh")
            self.assertFalse(self.root.exists())

    def test_linked_output_or_model_directory_is_rejected(self):
        for name in ("out", ".models"):
            target, link = self.base / "other", self.base / name
            if link.exists():
                link.rename(target)
            else:
                target.mkdir()
            if os.name == "nt":
                import _winapi
                _winapi.CreateJunction(str(target), str(link))
            else:
                link.symlink_to(target, target_is_directory=True)
            try:
                with self.assertRaisesRegex(Rejected, "linked staging path"):
                    self.initialize()
                self.assertFalse((target / self.root.name).exists())
            finally:
                if link.is_junction():
                    link.rmdir()
                else:
                    link.unlink()
                target.rename(link)

    def test_restrictive_umask_only_new_mount_copies_are_readable(self):
        paths = [self.base / ".models/model.onnx", self.source / "sources/prop-care.md",
                 self.base / "portable/hba.conf"]
        self.root.parent.mkdir(mode=0o700)
        if os.name == "posix":
            for path in paths:
                path.chmod(0o600)
        before = [(p.stat().st_mode, p.read_bytes()) for p in paths]
        parent_mode = self.root.parent.stat().st_mode
        saved = os.umask(0o077)
        try:
            with patch.object(starter, "owned", return_value=self.rows()), \
                    patch.object(starter, "wait_ready"):
                self.initialize()
        finally:
            os.umask(saved)
        self.assertEqual(before, [(p.stat().st_mode, p.read_bytes()) for p in paths])
        self.assertEqual(parent_mode, self.root.parent.stat().st_mode)
        for path, target in zip(paths, ["model.onnx", "pack/sources/prop-care.md", "hba.conf"]):
            copy = self.root / target
            self.assertFalse(path.samefile(copy))
            self.assertEqual(path.read_bytes(), copy.read_bytes())
            if os.name == "posix":
                self.assertEqual(copy.stat().st_mode & 0o777, 0o644)
        if os.name == "posix":
            for path in ("pack", "pack/sources"):
                self.assertEqual((self.root / path).stat().st_mode & 0o777, 0o755)
            for path in (self.root, self.root / "work"):
                self.assertEqual(path.stat().st_mode & 0o777, 0o700)

    @staticmethod
    def rows():
        return [(name, str(i) * 64, True) for i, name in enumerate(starter.SERVICES, 1)]

    def test_partial_up_only_stops_running_owned_ids(self):
        def pod(*args, env=None):
            if args[0] == "compose":
                self.instance = env["DI_INIT"]
                raise RuntimeError("partial up")
            if args[0] == "ps" and "--no-trunc" in args:
                return "\n".join(row[1] for row in self.rows())
            if args[0] == "inspect":
                items = []
                for i, (role, cid, _) in enumerate(self.rows()):
                    labels = {"io.di.init": self.instance if i != 1 else "previous",
                              "com.docker.compose.project": self.root.name if i != 2 else "other",
                              "com.docker.compose.service": role if i != 3 else "unknown"}
                    items.append({"Config": {"Labels": labels}, "Id": cid,
                                  "State": {"Running": i < 4}})
                return json.dumps(items)
            return ""
        self.pod.side_effect = pod
        with self.assertRaisesRegex(RuntimeError, "partial up"):
            self.initialize()
        self.assertEqual(self.pod.call_args.args, ("stop", "1" * 64))
        self.assertTrue((self.root / "instance").is_file())
        self.assertFalse((self.root / "services.json").exists())

    def test_readiness_failure_keeps_ids_and_original_error_even_if_cleanup_fails(self):
        with patch.object(starter, "owned", side_effect=[self.rows(), OSError("inspect failed")]), \
                patch.object(starter, "wait_ready", side_effect=RuntimeError("not ready")), \
                redirect_stderr(io.StringIO()) as err:
            with self.assertRaisesRegex(RuntimeError, "not ready"):
                self.initialize()
        self.assertIn("cleanup failed", err.getvalue())
        self.assertEqual(starter.service_ids("fresh"), {s: cid for s, cid, _ in self.rows()})

    def test_db_requires_pid_one_then_private_socket(self):
        with patch("starter.time.sleep") as sleep, patch("starter.subprocess.run") as run:
            run.side_effect = [CompletedProcess([], code) for code in (1, 1, 0)]
            starter.wait_ready("db")
        self.assertEqual(sleep.call_count, 2)
        probe = run.call_args.args[0][-1]
        self.assertIn('/proc/1/comm)" = postgres ] && pg_isready -h /run/di/socket', probe)

    def test_invalid_replay_does_no_work(self):
        with patch.object(starter, "worker") as worker:
            for value in ("-1", "+1", " 0", "1_1", "zero", "9" * 300, str(2**63)):
                with self.assertRaisesRegex(Rejected, "generation"):
                    starter.main(["fresh", "replay", "r1", value])
            worker.assert_not_called()

    def test_empty_stdout_shows_bounded_stderr(self):
        with patch("starter.subprocess.run", return_value=CompletedProcess(
                [], 2, "  ", "argument error " + "a" * 300 + "excess")):
            with self.assertRaisesRegex(RuntimeError, "source exit 2 argument error") as exc:
                starter.worker("fresh", ["source"], services={"reader": "1" * 64})
        self.assertNotIn("excess", str(exc.exception))
