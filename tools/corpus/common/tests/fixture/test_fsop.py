#!/usr/bin/env python3
"""The ioctl arguments fsop.py builds, with the ioctl replaced: python tools/corpus/common/tests/fixture/test_fsop.py"""
import ctypes
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import fsop  # noqa: E402


class Arguments(unittest.TestCase):
    def call(self, fn, *args):
        seen = []

        def ioctl(fd, number, arg, *rest):
            signature = None
            if number == fsop.FS_IOC_ENABLE_VERITY:   # read while the buffer the argument points to still lives
                size, pointer = struct.unpack_from("<I4xQ", arg, 24)
                signature = ctypes.string_at(pointer, size) if size else b""
            seen.append((number, bytes(arg), signature))

        with mock.patch.object(fsop, "fcntl", mock.Mock(ioctl=ioctl), create=True), \
                mock.patch.object(fsop.os, "O_DIRECTORY", 0, create=True), mock.patch.object(fsop.os, "open", return_value=0), \
                mock.patch.object(fsop.os, "close"), mock.patch.object(fsop, "add_key", return_value=b"k" * 16):
            fn(*args)
        return seen

    def test_data_unit_size_is_byte_four_of_the_v2_policy(self):
        for given, want in (((), 0), ((9,), 9)):
            (_, pol, _), = self.call(fsop.crypt_dir, "d", "s", 2, "aes-256-xts", "aes-256-cts", 0, *given)
            self.assertEqual((pol[:5], len(pol)), (bytes([2, 1, 4, 0, want]), 24))
        with self.assertRaises(ValueError):
            self.call(fsop.crypt_dir, "d", "s", 1, "aes-256-xts", "aes-256-cts", 0, 9)

    @unittest.skipUnless(fsop.fcntl, "no fcntl on this system")
    def test_tune_sb_sets_the_reserved_owner(self):
        got = []
        with mock.patch.object(fsop.fcntl, "ioctl", lambda fd, n, a: got.append(a)), mock.patch.object(fsop.os, "open", return_value=0), \
                mock.patch.object(fsop.os, "O_DIRECTORY", 0, create=True), mock.patch.object(fsop.os, "close"):
            fsop.tune_sb("m", {"reserved_uid": 70000, "reserved_gid": 80000}, {})
        self.assertEqual((struct.unpack_from("<I", got[0], 0)[0], struct.unpack_from("<II", got[0], 44)), (0xC0, (70000, 80000)))

    def test_signature_is_passed_with_its_size(self):
        for n in (0, 3840):
            (_, arg, signature), = self.call(fsop.verity, "f", "sha256", 4096, "", n)
            self.assertEqual((len(arg), signature), (128, fsop.signature_bytes(n)))
            self.assertEqual(len(signature), n)


if __name__ == "__main__":
    unittest.main()
