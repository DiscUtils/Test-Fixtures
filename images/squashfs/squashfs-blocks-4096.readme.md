# squashfs-blocks-4096

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 31 inodes, 2 fragment blocks, an export table.

One disk for 4 cases, each in the folder /cases/<ID>: blocks of 4096 bytes. The other folders under /cases belong to cases taken out on 2026-12-27 (reduced.tsv).
A reader with the mistake of SQUASHFS-SPARSE-009 gives a hole a place among the stored blocks: the data behind it is wrong.
On this image `hole-takes-room` (other data) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-FILE-024 goes by the superblock's flag: the raw blocks among the compressed ones fail.
On this image `data-raw-by-flag` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-FRAG-024 does not read the tail: zeros in its place.
On this image `tail-dropped` (silent zeros) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-FRAG-032 takes a block of no bytes for an error: the file fails.
On this image `hole-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
