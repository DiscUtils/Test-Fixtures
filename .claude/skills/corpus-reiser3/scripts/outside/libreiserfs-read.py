#!/usr/bin/env python3
"""Reads a ReiserFS volume with libreiserfs 0.3.0.5 (progsreiserfs). No log replay, no attributes.
The walk opens objects by the key in the folder entry; --paths uses the library's path lookup."""
import sys
from outside_common import HelperReader, main


class LibReiserfs(HelperReader):
    name = "libreiserfs"
    binary = "/opt/corpus/tools/progsreiserfs-0.3.0.5-read/bin/libreiserfs-read"
    root = b"1:2"


if __name__ == "__main__":
    sys.exit(main(LibReiserfs()))
