# squashfs-val-blocks-4096

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 31 inodes, 2 fragment blocks, an export table.

One disk for 3 cases, each in the folder /cases/<ID>: blocks of 4096 bytes. The other folders under /cases belong to cases taken out on 2026-12-27 (reduced.tsv) and in round 11 (candidates.tsv).
A reader with the mistake of SQUASHFS-VAL-FILE-010 goes by the superblock's flag: the raw blocks among the compressed ones fail.
On this image `data-raw-by-flag` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-VAL-FILE-015 gives a hole a place among the stored blocks: the data behind it is wrong.
On this image `hole-takes-room` (other data) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-VAL-FRAG-005 does not read the tail: zeros in its place.
On this image `tail-dropped` (silent zeros) of `wrongreaders.py` differs from Linux.
