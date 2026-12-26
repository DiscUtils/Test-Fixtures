# squashfs-over-4g

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 8 inodes, an export table.

One disk for 3 cases, each in the folder /cases/<ID>: files above 4 GiB with holes.
A reader with the mistake of SQUASHFS-FILE-011 keeps 32 bits of the size: the file is short by 4 GiB.
On this image `file-size-32` (other data) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-SPARSE-012 keeps 32 bits of the size: the file is short by 4 GiB.
On this image `file-size-32` (other data) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-SPARSE-019 keeps 32 bits of the size: the file is short by 4 GiB.
On this image `file-size-32` (other data) of `wrongreaders.py` differs from Linux.
