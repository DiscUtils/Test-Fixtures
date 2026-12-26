# squashfs-frag-008

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 1026 inodes, 1025 fragment blocks, an export table.

SQUASHFS-FRAG-008: Fragment table of more than 1024 entries over three metadata blocks: index of 3 pointers.
A reader with the mistake looks for all entries in the first metadata block: the files from fragment 512 on fail.
On this image `fragments-one-block` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
