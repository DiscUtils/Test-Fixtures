# squashfs-val-dir-005

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 259 inodes, an export table.

SQUASHFS-VAL-DIR-005: Directory of 257 entries: split into two runs (256 + 1), second header count field 0, both runs with the same start_block.
A reader with the mistake reads the first header's entries only: the last name is missing.
On this image `one-header` (other data) of `wrongreaders.py` differs from Linux.
