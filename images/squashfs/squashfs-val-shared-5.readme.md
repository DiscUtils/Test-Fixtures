# squashfs-val-shared-5

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 4 inodes, 1 fragment block, an export table, 1 attribute list.

SQUASHFS-VAL-FILE-007: Extended regular file with start_block above 2^32 (data beyond 4 GiB in the image); SQUASHFS-VAL-FRAG-006: fragment start_block above 4 GiB (64-bit).
A reader with the mistake of SQUASHFS-VAL-FILE-007 keeps 32 bits of the place: another file's data.
On this image `start-32` (other data) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-VAL-FRAG-006 keeps 32 bits of the fragment block's place: other bytes.
On this image `fragment-32` (other data) of `wrongreaders.py` differs from Linux.
