# btrfs-chk-xattr-013

**Facts** (generated from the build log and the tally): a 128 MiB image.

The access ACL of /f is a sound version 2 value of six whole entries, except that the first entry's tag is 64, a type that no reader knows (the known tags are 1, 2, 4, 8, 16 and 32). A careless reader skips that entry or takes it for a known one and returns an ACL of /f without its owner's permissions. Right: reading the ACL fails (Linux returns EINVAL from getxattr), and /f and every other file still read. It is the unknown tag beside btrfs-chk-xattr-010, which holds the unknown version.
