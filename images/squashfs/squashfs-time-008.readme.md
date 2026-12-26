# squashfs-time-008

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table.

SQUASHFS-TIME-008: Source mtime clamped to a ceiling (below the ceiling unchanged, above set to the ceiling).
A reader with the mistake gives each object the volume's time.
On this image `time-of-volume` (other data) of `wrongreaders.py` differs from Linux.
