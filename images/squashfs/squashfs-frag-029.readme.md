# squashfs-frag-029

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table.

SQUASHFS-FRAG-029: fragment_table_start points to the le64 index array after the entry metadata blocks; table must end before the next table.
A reader with the mistake does not read the tail: the file is zeros.
On this image `tail-dropped` (silent zeros) of `wrongreaders.py` differs from Linux.
