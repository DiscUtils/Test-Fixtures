# squashfs-frag-010

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table.

SQUASHFS-FRAG-010: Fragment table metadata block stored uncompressed (header bit 15 set) with superblock flag UNCOMPRESSED_FRAGMENTS (bit 3) set.
A reader with the mistake takes every block of the fragment table for compressed: no tail can be read.
On this image `fragment-never-raw` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
