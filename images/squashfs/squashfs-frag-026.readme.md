# squashfs-frag-026

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 7 inodes, 1 fragment block, an export table.

SQUASHFS-FRAG-026: fragment block shared by tails of >2 files across different directories.
A reader with the mistake takes the fragment block's first bytes: another file's tail.
On this image `tail-at-zero` (other data) of `wrongreaders.py` differs from Linux.
