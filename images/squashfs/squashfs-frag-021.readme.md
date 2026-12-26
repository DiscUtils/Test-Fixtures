# squashfs-frag-021

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 513 inodes, 512 fragment blocks, an export table.

SQUASHFS-FRAG-021: Fragment table with 512 entries (one full metadata block, 1 index pointer) and with 513 entries (a second metadata block holding one entry, 2 index pointers) [512].
A reader with the mistake looks for all entries in the first metadata block: the files of fragment 512 fail.
On this image `tail-dropped` (silent zeros) of `wrongreaders.py` differs from Linux.
