import tempfile
import unittest

from logrot.cli import main


class KeepGuardTest(unittest.TestCase):
    def test_zero_keep_exits_two(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(main(["--dir", tmp, "--keep", "0"]), 2)

    def test_negative_keep_exits_two(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(main(["--dir", tmp, "--keep", "-3"]), 2)
