# squashfs-owner-011

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2049 inodes, an export table.

SQUASHFS-OWNER-011: Id table of exactly 2048 entries: one metadata block full (8192 bytes of ids), one index word.
A reader with the mistake takes the index for the id: small numbers for all owners.
On this image `ids-direct` (other data) of `wrongreaders.py` differs from Linux.
