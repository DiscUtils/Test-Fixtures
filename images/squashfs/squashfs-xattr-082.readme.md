# squashfs-xattr-082

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table, 1 attribute list.

SQUASHFS-XATTR-082: Source tree xattr with an unrecognised prefix (e.g. system.posix_acl_access): writers skip it, the image has no entry.
Gives an attribute that the volume does not hold; no reader is named: the image holds nothing of the attribute that was left out.
