#!/usr/bin/env python3
"""tally_ext4.logdump: a `debugfs logdump` that never ends is stopped and gives None; one that ends gives its lines."""
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[5] / "tools" / "corpus" / "common"))
import tally_ext4  # noqa: E402


class Logdump(unittest.TestCase):
    def test_endless_log_is_stopped(self):
        argv = [sys.executable, "-c", "while True: print('Found sequence 2: revoke table')"]
        self.assertIsNone(tally_ext4.logdump(None, dict(os.environ), argv=argv, cap=4096))

    def test_log_with_an_end(self):
        argv = [sys.executable, "-c", "print('one'); print('two')"]
        self.assertEqual(tally_ext4.logdump(None, dict(os.environ), argv=argv, cap=4096), ["one", "two"])


if __name__ == "__main__":
    unittest.main()
