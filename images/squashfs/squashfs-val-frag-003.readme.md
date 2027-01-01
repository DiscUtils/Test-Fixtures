# squashfs-val-frag-003

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 514 inodes, 513 fragment blocks, an export table.

SQUASHFS-VAL-FRAG-003: Fragment table of 513 entries: spills into a second metadata block, two index pointers.
A reader with the mistake looks for all entries in the first metadata block: the files of fragment 512 fail.
On this image `fragments-one-block` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
