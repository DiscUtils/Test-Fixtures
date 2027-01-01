# squashfs-val-owner-004

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 4 inodes, 1 fragment block, an export table.

SQUASHFS-VAL-OWNER-004: Two ids (distinct uid and gid): no_ids 2.
A reader with the mistake takes the owner's id for the group's too.
On this image `gid-is-uid` (other data) and `ids-direct` (other data) of `wrongreaders.py` differs from Linux.
