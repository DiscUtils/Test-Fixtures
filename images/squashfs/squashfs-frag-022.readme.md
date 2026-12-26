# squashfs-frag-022

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 4 inodes, 2 fragment blocks, an export table.

SQUASHFS-FRAG-022: Fragment entry size word equal to the block size (a full fragment block) and a smaller one for the last, partial fragment block.
A reader with the mistake takes the fragment block's first bytes: another file's tail.
On this image `tail-at-zero` (other data) of `wrongreaders.py` differs from Linux.
