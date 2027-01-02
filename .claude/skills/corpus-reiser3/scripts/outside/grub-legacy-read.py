#!/usr/bin/env python3
"""Reads a ReiserFS volume with GRUB legacy 0.97's fsys_reiserfs.c, compiled unchanged, which
replays the log in memory. No label, uuid or attributes. See legacy/harness.c for its limits."""
import sys
from outside_common import HelperReader, main


class Legacy(HelperReader):
    name = "grub-legacy-reiserfs"
    binary = "/opt/corpus/tools/grub-legacy-0.97-reiserfs/bin/grub-legacy-reiserfs"
    tokens_are_paths = True


if __name__ == "__main__":
    sys.exit(main(Legacy()))
