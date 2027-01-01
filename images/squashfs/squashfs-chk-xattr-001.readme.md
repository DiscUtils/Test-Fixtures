# squashfs-chk-xattr-001

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table, 1 attribute list.

SQUASHFS-CHK-XATTR-001: entry type with prefix id 3 (unassigned, e.g. system.posix_acl_*): handler NULL, entry skipped in list, get never matches (reader-only).
A reader with the mistake gives an unknown prefix a name, or takes it for an error or for the end of the list.
On this image `xattr-unknown-shown` (other data) and `xattr-unknown-error` (refuses what Linux reads) and `xattr-unknown-ends` (silent zeros) of `wrongreaders.py` differs from Linux.
