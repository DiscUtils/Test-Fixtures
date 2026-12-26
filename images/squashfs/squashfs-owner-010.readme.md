# squashfs-owner-010

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table.

SQUASHFS-OWNER-010: id table in first-use order, not ascending: id 2000 at index 0, id 1000 at index 1 (the index of an owner depends on the writer's order).
A reader with the mistake takes the index for the id: small numbers for all owners.
On this image `ids-direct` (other data) of `wrongreaders.py` differs from Linux.
