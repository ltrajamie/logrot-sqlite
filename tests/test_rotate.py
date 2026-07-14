import gzip
import tempfile
import unittest
from pathlib import Path

from logrot.cli import main
from logrot.rotate import archive_name, parse_size, rotate, should_rotate
from logrot.store import RotationStore


class ParseSizeTest(unittest.TestCase):
    def test_plain_bytes(self):
        self.assertEqual(parse_size("10485760"), 10485760)

    def test_suffixes(self):
        self.assertEqual(parse_size("10m"), 10 * 1024 * 1024)
        self.assertEqual(parse_size("2K"), 2048)

    def test_rejects_garbage(self):
        with self.assertRaises(ValueError):
            parse_size("ten")
        with self.assertRaises(ValueError):
            parse_size("")


class RotateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_skips_small_files(self):
        log = self.dir / "access.log"
        log.write_text("small\n")
        self.assertIsNone(rotate(log, 1024))

    def test_compresses_and_truncates(self):
        log = self.dir / "access.log"
        log.write_text("x" * 2048)
        rotation = rotate(log, 1024, stamp="20240101T000000")
        self.assertIsNotNone(rotation)
        self.assertEqual(rotation.bytes_in, 2048)
        self.assertEqual(rotation.archive.name, "access.log.20240101T000000.gz")
        self.assertEqual(log.read_text(), "")
        with gzip.open(rotation.archive, "rb") as handle:
            self.assertEqual(len(handle.read()), 2048)

    def test_archive_name_keeps_directory(self):
        target = archive_name(self.dir / "error.log", stamp="tag")
        self.assertEqual(target.parent, self.dir)
        self.assertEqual(target.name, "error.log.tag.gz")

    def test_missing_file_is_not_rotated(self):
        self.assertFalse(should_rotate(self.dir / "nope.log", 1))


class StoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.store = RotationStore(self.dir / "index.sqlite3")

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()

    def test_records_and_totals(self):
        source = self.dir / "a.log"
        self.store.record(source, self.dir / "a.log.1.gz", 100, "20240101T000000")
        self.store.record(source, self.dir / "a.log.2.gz", 250, "20240102T000000")
        self.assertEqual(self.store.total_bytes(source), 350)
        self.assertEqual(len(self.store.archives_for(source)), 2)

    def test_prune_removes_old_archives(self):
        source = self.dir / "a.log"
        kept = self.dir / "a.log.2.gz"
        dropped = self.dir / "a.log.1.gz"
        kept.write_bytes(b"new")
        dropped.write_bytes(b"old")
        self.store.record(source, dropped, 10, "20240101T000000")
        self.store.record(source, kept, 10, "20240102T000000")
        removed = self.store.prune(source, keep=1)
        self.assertEqual(removed, [str(dropped)])
        self.assertFalse(dropped.exists())
        self.assertTrue(kept.exists())


class CliTest(unittest.TestCase):
    def test_dry_run_leaves_files_alone(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "access.log"
            log.write_text("y" * 4096)
            code = main(["--dir", tmp, "--max-bytes", "1024", "--dry-run", "--json"])
            self.assertEqual(code, 0)
            self.assertEqual(len(log.read_text()), 4096)

    def test_rejects_zero_keep(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(main(["--dir", tmp, "--keep", "0"]), 2)
