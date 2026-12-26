# squashfs-raw-data

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 9 inodes, an export table.

One disk for 3 cases, each in the folder /cases/<ID>: data blocks stored as they are.
A reader with the mistake of SQUASHFS-FILE-020 decompresses a block that is stored as it is: the read fails.
On this image `data-never-raw` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-FILE-021 expects each tail in a fragment: the end of the file is missing.
On this image `tail-block-lost` (silent zeros) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-DUP-015 decompresses a block that is stored as it is: the read fails.
On this image `data-never-raw` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
