# squashfs-meta-006

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 41 inodes.

SQUASHFS-META-006: flag NOI clear while some metadata blocks have bit 15 set: flag informational, reader reads per-block bit (mixed blocks; the typical compressible-fallback).
A reader with the mistake goes by the flag, which says compressed: what lies in the raw blocks fails.
On this image `meta-raw-by-flag` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
