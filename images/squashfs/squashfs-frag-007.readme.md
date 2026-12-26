# squashfs-frag-007

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 514 inodes, 513 fragment blocks, an export table.

SQUASHFS-FRAG-007: Fragment table of 513 entries: spills into a second metadata block, two index pointers; SQUASHFS-FRAG-021: Fragment table with 512 entries (one full metadata block, 1 index pointer) and with 513 entries (a second metadata block holding one entry, 2 index pointers).
A reader with the mistake of SQUASHFS-FRAG-007 looks for all entries in the first metadata block: the files of fragment 512 fail.
On this image `fragments-one-block` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-FRAG-021 looks for all entries in the first metadata block: the files of fragment 512 fail.
On this image `fragments-one-block` (refuses what Linux reads) and `tail-dropped` (silent zeros) of `wrongreaders.py` differs from Linux.
