# squashfs-name-005-v1

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table.

SQUASHFS-NAME-005: Names with non-ASCII bytes (UTF-8 multibyte) and invalid UTF-8 bytes, compared bytewise [valid UTF-8 multibyte].
A reader with the mistake orders names by signed bytes: a lookup ends before it gets to them.
On this image `signed-bytes` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
