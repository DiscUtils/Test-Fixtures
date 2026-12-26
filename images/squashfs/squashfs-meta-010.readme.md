# squashfs-meta-010

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, an export table.

SQUASHFS-META-010: metadata block header 2 bytes straddling a device-block boundary (length byte in next block).
A reader with the mistake reads a block's two header bytes from one disk block only: what lies in it fails.
On this image `header-in-one-block` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
