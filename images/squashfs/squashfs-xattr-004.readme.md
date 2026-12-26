# squashfs-xattr-004

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table, 1 attribute list.

SQUASHFS-XATTR-004: entry type with prefix id 3 (unassigned, e.g. system.posix_acl_*): handler NULL, entry skipped in list, get never matches (reader-only).
A reader with the mistake takes an unknown prefix for an error, or for the end of the list: the file's other attributes are lost too.
On this image `xattr-unknown-error` (refuses what Linux reads) and `xattr-unknown-ends` (silent zeros) of `wrongreaders.py` differs from Linux.
