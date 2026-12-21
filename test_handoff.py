"""Host handoff checks. No engine, model download or image build required."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import call, patch

import starter


class HandoffTests(unittest.TestCase):
    def test_models_only_verifies_e5_without_podman(self):
        with patch.object(starter, "pod", side_effect=AssertionError), \
                patch.object(starter, "asset") as asset:
            result = starter.main(["models"])
        folder = starter.BASE / ".models"
        self.assertEqual(asset.call_args_list, [
            call("model.onnx", folder, download=True),
            call("tokenizer.json", folder, download=True)])
        self.assertEqual(set(result), {"model.onnx", "tokenizer.json"})

    def test_bad_cache_blocks_bootstrap_and_init_before_new_state(self):
        with TemporaryDirectory(dir=starter.BASE) as tmp, patch.object(starter, "BASE", Path(tmp)):
            models = Path(tmp) / ".models"
            models.mkdir()
            (models / "model.onnx").write_bytes(b"corrupt")
            with patch("retrieval.assets.urlopen", side_effect=AssertionError), \
                    patch.object(starter, "pod", return_value="") as pod:
                with self.assertRaisesRegex(ValueError, "digest mismatch"):
                    starter.main(["models"])
                with self.assertRaisesRegex(ValueError, "digest mismatch"):
                    starter.main(["fresh", "init", "examples/briar"])
                self.assertFalse(starter.project("fresh").exists())
                self.assertFalse(any(c.args[0] == "compose" for c in pod.call_args_list))

    @staticmethod
    def inspect(command, action, tag, *, arch="amd64"):
        if (command, action) != ("image", "inspect"):
            raise AssertionError("expected inspect only")
        identity = ("1" if "pipeline" in tag else "2") * 64
        return json.dumps([{"RepoTags": [tag], "Id": "sha256:" + identity,
                            "Digest": "sha256:" + "f" * 64, "Os": "linux", "Architecture": arch}])

    def test_default_and_private_names_and_platform(self):
        with patch.dict(os.environ), patch.object(starter, "pod", side_effect=self.inspect):
            os.environ.pop("DI_STARTER_TAG", None)
            self.assertEqual(starter.image_name("query"), "localhost/di-query:1.5.0-review1")
            os.environ["DI_STARTER_TAG"] = "source14"
            pair = starter.main(["images"])
            self.assertEqual(pair["query"]["tag"], "localhost/di-query:source14")
            self.assertEqual(pair["pipeline"]["platform"], "linux/amd64")
            self.assertEqual(starter.image_set(), {"pipeline": "1" * 64, "query": "2" * 64})
            self.assertNotEqual(pair["query"]["id"], pair["query"]["digest"].split(":")[1])
            os.environ["DI_STARTER_TAG"] = "../other"
            with self.assertRaisesRegex(ValueError, "invalid DI_STARTER_TAG"):
                starter.images()

    def test_incorrect_image_identity_or_architecture_is_rejected(self):
        def mismatch(*args):
            return self.inspect(*args, arch="arm64")

        def wrong_tag(*args):
            return self.inspect(*args).replace("localhost/", "unrelated/")

        def duplicate(*args):
            return self.inspect(*args).replace("2" * 64, "1" * 64)

        for fake in (mismatch, wrong_tag, duplicate):
            with self.subTest(fake=fake), patch.object(starter, "pod", side_effect=fake):
                with self.assertRaises(ValueError):
                    starter.images()

    def test_build_and_inspect_select_same_tag_without_changing_context(self):
        with TemporaryDirectory(dir=starter.BASE) as tmp, patch.object(starter, "BASE", Path(tmp)), \
                patch.dict(os.environ, DI_STARTER_TAG="source14"), \
                patch.object(starter, "models") as models, patch.object(starter, "pod") as pod:
            for name in starter.CONTEXT:
                p = Path(tmp) / name
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(b"test")
            pod.side_effect = lambda *args, **kw: self.inspect(*args) if args[0] == "image" else None
            starter.main(["build"])
            models.assert_called_once_with(download=True)
            self.assertEqual([c.args[-2] for c in pod.call_args_list if c.args[0] == "build"],
                             ["localhost/di-pipeline:source14", "localhost/di-query:source14"])
            self.assertEqual([c.args[-1] for c in pod.call_args_list if c.args[0] == "image"],
                             ["localhost/di-pipeline:source14", "localhost/di-query:source14"])

    def test_shared_relabel_only_on_staged_binds(self):
        import yaml

        doc = yaml.safe_load((starter.BASE / "compose.starter.yaml").read_bytes())
        inputs = {f"${{DI_ROOT}}/{name}:/models/{name}:ro,z" for name in starter.MODELS}
        inputs.add("${DI_ROOT}/pack:/pack:ro,z")
        expected = {
            "db": {"${DI_ROOT}/hba.conf:/etc/di_hba.conf:ro,z",
                   "${DI_ROOT}/ident.conf:/etc/di_ident.conf:ro,z"},
            "pipeline": inputs | {"${DI_ROOT}/work:/work:rw,z"},
            "loader": inputs | {"${DI_ROOT}/work:/work:ro,z"},
            "reader": inputs, "limited": inputs, "outsider": inputs,
        }
        self.assertEqual(doc["services"].keys(), expected.keys())
        for role, service in doc["services"].items():
            with self.subTest(role=role):
                binds = set()
                for mount in service["volumes"]:
                    if mount.startswith(("pg_data:", "pg_socket:")):
                        self.assertNotIn("z", mount.lower())
                    else:
                        binds.add(mount)
                self.assertEqual(binds, expected[role])
