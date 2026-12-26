# squashfs-topic-holes

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 22 inodes, an export table, 1 attribute list.

One disk for 10 cases, each in the folder /cases/<ID>: files with holes.
A reader with the mistake of SQUASHFS-SPARSE-001 knows the basic types only: the file fails.
On this image `extended-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-SPARSE-002 leaves the sparse bytes out of the size: the file is short.
On this image `sparse-taken` (other data) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-SPARSE-003 counts the holes in st_blocks.
On this image `sparse-ignored` (other data) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-SPARSE-005 knows holes in extended files only: the file fails.
On this image `hole-in-basic-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-SPARSE-006 takes a block of no bytes for an error: the file fails.
On this image `hole-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-SPARSE-010 takes a block of no bytes for an error: the file's end cannot be read.
On this image `hole-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-SPARSE-015 takes a block of no bytes for an error: the file fails.
On this image `hole-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-SPARSE-016 takes a block of no bytes for an error: the file fails.
On this image `hole-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-SPARSE-020 gives a hole a place among the stored blocks: the data behind it is wrong.
On this image `hole-takes-room` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-SPARSE-025 expects each tail in a fragment: the file has no block at all.
On this image `hole-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
