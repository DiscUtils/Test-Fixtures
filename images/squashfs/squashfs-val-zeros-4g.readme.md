# squashfs-val-zeros-4g

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 8 inodes, an export table.

One disk for 2 cases, each in the folder /cases/<ID>: files of 4 GiB of stored zeros. The other folders under /cases belong to cases taken out on 2026-12-27 (reduced.tsv).
A reader with the mistake of SQUASHFS-VAL-FILE-005 takes the size for a signed number: the file fails.
On this image `file-size-signed` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-VAL-FILE-006 keeps 32 bits of the size: the file is empty.
On this image `file-size-32` (other data) of `wrongreaders.py` differs from Linux.
