"""Host tests use only synthetic byte streams in temporary project directories."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
import unittest
from unittest.mock import patch

from retrieval import assets


class Downloads(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory(dir=".")
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "nested" / "models"
        self.path = self.folder / "tiny.bin"
        pin = sha256(b"complete").hexdigest()
        replacement = patch.dict(assets.FILES, {"tiny.bin": ("example/tiny.bin", pin)})
        replacement.start()
        self.addCleanup(replacement.stop)

    def fetch(self):
        return assets.asset(self.path.name, self.folder, download=True)

    def test_nested_directory_and_cache(self):
        with patch.object(assets, "urlopen", return_value=BytesIO(b"complete")) as url:
            self.assertEqual(Path(self.fetch()), self.path)
            self.assertEqual(Path(self.fetch()), self.path)
            url.assert_called_once()
        self.assertEqual(list(self.folder.iterdir()), [self.path])

    def test_failures_clean_only_the_current_download(self):
        self.folder.mkdir(parents=True)
        other = self.folder / "tiny.bin.part"
        other.write_bytes(b"unrelated")

        class BrokenStream(BytesIO):
            def read(self, size=-1):
                if self.tell():
                    raise OSError("broken stream")
                return super().read(size)

        for stream, error in ((BrokenStream(b"half"), OSError), (BytesIO(b"bad"), ValueError)):
            with patch.object(assets, "urlopen", return_value=stream), self.assertRaises(error):
                self.fetch()
            self.assertEqual(list(self.folder.iterdir()), [other])
        with patch.object(assets, "urlopen", return_value=BytesIO(b"complete")), \
                patch.object(Path, "rename", side_effect=OSError("locked")), \
                self.assertRaisesRegex(OSError, "locked"):
            self.fetch()
        self.assertEqual(list(self.folder.iterdir()), [other])
        self.assertEqual(other.read_bytes(), b"unrelated")

    def test_winner_is_verified_if_windows_blocks_replacement(self):
        def locked(temp, target):
            target.write_bytes(b"complete")
            raise PermissionError("already open")

        with patch.object(assets, "urlopen", return_value=BytesIO(b"complete")), \
                patch.object(Path, "rename", locked):
            self.assertEqual(Path(self.fetch()), self.path)
        self.assertEqual(list(self.folder.iterdir()), [self.path])

    def test_corrupt_winner_is_never_accepted(self):
        def lost_race(temp, target):
            target.write_bytes(b"invalid")
            raise FileExistsError

        with patch.object(assets, "urlopen", return_value=BytesIO(b"complete")), \
                patch.object(Path, "rename", lost_race), self.assertRaisesRegex(ValueError, "digest"):
            self.fetch()
        self.assertEqual(list(self.folder.iterdir()), [self.path])

    def test_concurrent_downloads_use_different_temporary_files(self):
        both_open = Barrier(2, timeout=10)

        class ConcurrentStream(BytesIO):
            def read(self, size=-1):
                if not self.tell():
                    both_open.wait()
                return super().read(size)

        with patch.object(assets, "urlopen", side_effect=lambda *a, **k: ConcurrentStream(b"complete")):
            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(lambda _: self.fetch(), range(2)))
        self.assertEqual(results, [str(self.path)] * 2)
        self.assertEqual(list(self.folder.iterdir()), [self.path])
        self.assertEqual(self.path.read_bytes(), b"complete")


class ManualSelection(unittest.TestCase):
    def test_exact_document_and_edition(self):
        from retrieval.manual import manual_revision
        note = {"document": "workshop", "edition": "r1", "file": "notes.md", "revision_id": "n"}
        first = {"document": "mica-vane", "edition": "r1", "file": "mica-r1.pdf", "revision_id": "a"}
        second = {**first, "edition": "r2", "file": "mica-r2.pdf", "revision_id": "b"}
        body = {"revisions": [note, second, first]}
        self.assertEqual(manual_revision(body, "r1"), "a")
        self.assertEqual(manual_revision(body, "r2"), "b")
        for wrong in ([note], [first, first], [{**first, "file": "mica-r1.pdf.bak"}],
                      [{**first, "document": "other"}], [second]):
            with self.subTest(wrong=wrong), self.assertRaises(ValueError):
                manual_revision({"revisions": wrong}, "r1")
