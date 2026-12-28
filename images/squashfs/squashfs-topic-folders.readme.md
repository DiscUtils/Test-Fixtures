# squashfs-topic-folders

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 557 inodes, 1 fragment block, an export table, 1 attribute list.

One disk for 1 case, each in the folder /cases/<ID>: folders. The other folders under /cases belong to cases taken out on 2026-12-27 (reduced.tsv).
A reader with the mistake reads a header from an empty folder too: another folder's names.
On this image `header-at-least` (other data) of `wrongreaders.py` differs from Linux.
