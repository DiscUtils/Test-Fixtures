# squashfs-owner-003

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table.

SQUASHFS-OWNER-003: uid index and gid index differ (two id entries: uid 1000 at index 0, gid 2000 at index 1).
A reader with the mistake takes the owner's id for the group's too.
On this image `gid-is-uid` (other data) of `wrongreaders.py` differs from Linux.
