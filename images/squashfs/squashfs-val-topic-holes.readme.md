# squashfs-val-topic-holes

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 22 inodes, an export table, 1 attribute list.

One disk for 1 case, each in the folder /cases/<ID>: files with holes. The other folders under /cases belong to cases taken out on 2026-12-27 (reduced.tsv) and in round 11 (candidates.tsv).
A reader with the mistake takes a block of no bytes for an error: the file fails.
On this image `hole-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
