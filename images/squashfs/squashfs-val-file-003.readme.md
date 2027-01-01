# squashfs-val-file-003

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 51 inodes, 3 fragment blocks, an export table, 1 attribute list.

One disk for 1 case, each in the folder /cases/<ID>: files, their tails and links to them. The other folders under /cases belong to cases taken out on 2026-12-27 (reduced.tsv).
A reader with the mistake reads a word for the tail of an empty file: bytes of the next inode.
On this image `one-word-more` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
