# squashfs-blocks-4096

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 31 inodes, 2 fragment blocks, an export table.

One disk for 11 cases, each in the folder /cases/<ID>: blocks of 4096 bytes.
A reader with the mistake of SQUASHFS-SPARSE-007 gives a hole a place among the stored blocks: the data behind it is wrong.
On this image `hole-takes-room` (other data) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-SPARSE-009 gives a hole a place among the stored blocks: the data behind it is wrong.
On this image `hole-takes-room` (other data) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-SPARSE-021 takes no block for compressed, or all: a part of the file is wrong.
On this image `data-always-raw` (refuses what Linux reads) and `hole-takes-room` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-FILE-024 goes by the superblock's flag: the raw blocks among the compressed ones fail.
On this image `data-raw-by-flag` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-COMP-020 decompresses a block that is stored as it is: the read fails.
On this image `data-never-raw` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-COMP-021 decompresses a block that is stored as it is: the read fails.
On this image `data-never-raw` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-FRAG-024 does not read the tail: zeros in its place.
On this image `tail-dropped` (silent zeros) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-FRAG-032 takes a block of no bytes for an error: the file fails.
On this image `hole-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
SQUASHFS-ID-001: Counts the ids from 1: the root fails, and the mount with it; no reader is named: every volume has it, so a reader that is wrong here reads none.
SQUASHFS-ID-008: Takes the index for the id: wrong owners; no reader is named: every volume has it, so a reader that is wrong here reads none.
SQUASHFS-XATTR-057: Gives no attributes to any object, or those of a neighbour to a basic one; no reader is named: every volume has it, so a reader that is wrong here reads none.
