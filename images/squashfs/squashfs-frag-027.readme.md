# squashfs-frag-027

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 5 inodes, 3 fragment blocks, an export table.

SQUASHFS-FRAG-027: fragment block placed among data blocks vs at the end of the data area (writer ordering).
A reader with the mistake looks for each file's blocks behind those of the file before: reads a fragment block for data.
On this image `start-ignored` (other data) and `tail-dropped` (silent zeros) of `wrongreaders.py` differs from Linux.
