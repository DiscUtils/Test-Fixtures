"""fsop.py mksock leaves a socket inode. Run: python3 tools/corpus/common/tests/test_mksock.py"""
import os
import socket
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

FSOP = Path(__file__).resolve().parents[1] / "fsop.py"


class MkSock(unittest.TestCase):
    @unittest.skipUnless(hasattr(socket, "AF_UNIX") and os.name == "posix", "AF_UNIX socket inodes need a POSIX system")
    def test_socket_inode_stays(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "s")
            subprocess.run([sys.executable, str(FSOP), "mksock", p], check=True)
            self.assertTrue(stat.S_ISSOCK(os.lstat(p).st_mode))


if __name__ == "__main__":
    unittest.main()
