# btrfs-chk-xattr-010

**Facts** (generated from the build log and the tally): a 128 MiB image.

This does not hold here: The value of a system.posix_acl_access or system.posix_acl_default attribute is empty (BTRFS-VAL-XATTR-008) or a 4-byte version 2 header followed by whole 8-byte entries with tags 1, 2, 4, 8, 16 or 32. What a careless reader does with it: Reads the entries of a version that it does not know as permissions. Right: an error for the list, the file reads.
