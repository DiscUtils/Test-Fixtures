# squashfs-frag-006

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 513 inodes, 512 fragment blocks, an export table.

SQUASHFS-FRAG-006: Fragment table of exactly 512 entries (8192 bytes = one full metadata block): one index pointer.
A reader with the mistake does not read the tail: the files are zeros.
On this image `tail-dropped` (silent zeros) of `wrongreaders.py` differs from Linux.
