# squashfs-dup-018

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 4096-byte blocks, 4 inodes.

SQUASHFS-DUP-018: two file inodes with overlapping block ranges (a writer makes the identical-content form; a field edit makes the non-identical one).
A reader with the mistake looks for each file's blocks behind those of the file before: other bytes.
On this image `start-ignored` (other data) of `wrongreaders.py` differs from Linux.
