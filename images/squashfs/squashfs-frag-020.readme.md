# squashfs-frag-020

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 1025 inodes, 1024 fragment blocks, an export table.

SQUASHFS-FRAG-020: Fragment table with exactly 1024 entries: two full metadata blocks (8192 bytes each) and an index of 2 pointers.
A reader with the mistake looks for all entries in the first metadata block: the files from fragment 512 on fail.
On this image `fragments-one-block` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
