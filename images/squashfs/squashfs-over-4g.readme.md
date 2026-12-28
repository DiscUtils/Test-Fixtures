# squashfs-over-4g

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 8 inodes, an export table.

One disk for 1 case, each in the folder /cases/<ID>: files above 4 GiB with holes. The other folders under /cases belong to cases taken out on 2026-12-27 (reduced.tsv).
A reader with the mistake keeps 32 bits of the size: the file is short by 4 GiB.
On this image `file-size-32` (other data) of `wrongreaders.py` differs from Linux.
