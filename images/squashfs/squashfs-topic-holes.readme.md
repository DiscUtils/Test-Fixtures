# squashfs-topic-holes

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 22 inodes, an export table, 1 attribute list.

One disk for 2 cases, each in the folder /cases/<ID>: files with holes. The other folders under /cases belong to cases taken out on 2026-12-27 (reduced.tsv).
A reader with the mistake of SQUASHFS-SPARSE-006 takes a block of no bytes for an error: the file fails.
On this image `hole-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-SPARSE-010 takes a block of no bytes for an error: the file's end cannot be read.
On this image `hole-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
