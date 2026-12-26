# squashfs-frag-001

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 4 inodes, an export table.

SQUASHFS-FRAG-001: No fragments: superblock fragments=0 and flag NO_FRAG (bit 4, 0x0010) set; the reader does not read the fragment table.
A reader with the mistake reads a fragment table all the same: refuses the volume, or takes other bytes for it.
On this image `tail-block-lost` (silent zeros) of `wrongreaders.py` differs from Linux.
