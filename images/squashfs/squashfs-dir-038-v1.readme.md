# squashfs-dir-038-v1

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 302 inodes, 1 fragment block, an export table.

SQUASHFS-DIR-038: Directory of 300 entries all of one type (all directories; all regular files), several runs and metadata blocks [regular file (type 2)].
A reader with the mistake reads the first header's entries only: names are missing.
On this image `one-header` (other data) of `wrongreaders.py` differs from Linux.
