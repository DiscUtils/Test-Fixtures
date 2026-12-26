# squashfs-frag-030

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 4096-byte blocks, 2 inodes.

SQUASHFS-FRAG-030: file with sparse (all-zero) tail; SQUASHFS-FRAG-039: sparse (all-zero) tail of a 4196-byte file: the block list carries a 0 size word at the tail's index.
A reader with the mistake of SQUASHFS-FRAG-030 takes a block of no bytes for an error: the file's end cannot be read.
On this image `hole-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-FRAG-039 takes a block of no bytes for an error: the file's end cannot be read.
On this image `hole-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
