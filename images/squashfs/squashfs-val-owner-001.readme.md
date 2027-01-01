# squashfs-val-owner-001

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2048 inodes, 1 fragment block, an export table.

SQUASHFS-VAL-OWNER-001: no_ids = 2048 (exactly fills one 8192-byte metadata block of u32): one index word, boundary.
A reader with the mistake takes the index for the id: small numbers for all owners.
On this image `ids-direct` (other data) of `wrongreaders.py` differs from Linux.
