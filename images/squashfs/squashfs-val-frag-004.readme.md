# squashfs-val-frag-004

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table.

SQUASHFS-VAL-FRAG-004: File with full data blocks plus a tail end stored in a fragment at a nonzero offset inside the fragment block.
A reader with the mistake takes the fragment block's first bytes: another file's tail.
On this image `tail-at-zero` (other data) of `wrongreaders.py` differs from Linux.
