# squashfs-val-dir-016

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 259 inodes, an export table.

SQUASHFS-VAL-DIR-016: Extended directory whose listing offset field is non-zero so that (index + offset) wraps within metadata blocks (next_offset modulo 8192).
A reader with the mistake leaves the listing's own offset out: starts in the middle of an entry, and lookups fail.
On this image `index-offset-ignored` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
