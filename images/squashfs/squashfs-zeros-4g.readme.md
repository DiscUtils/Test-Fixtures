# squashfs-zeros-4g

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 8 inodes, an export table.

One disk for 3 cases, each in the folder /cases/<ID>: files of 4 GiB of stored zeros.
A reader with the mistake of SQUASHFS-FILE-008 takes the size for a signed number: the file fails.
On this image `file-size-signed` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-FILE-009 keeps 32 bits of the size: the file is empty.
On this image `file-size-32` (other data) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-FILE-030 keeps 32 bits of the size: the file is short by 4 GiB.
On this image `file-size-32` (other data) of `wrongreaders.py` differs from Linux.
