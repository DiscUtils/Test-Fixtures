# squashfs-val-name-005

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 6 inodes, 1 fragment block, an export table.

SQUASHFS-VAL-NAME-005: Names with a long common prefix differing at the last byte, and a name that is a prefix of the next (lookup length check with strncmp).
A reader with the mistake compares the first bytes of a name only: one file for two names.
On this image `eight-bytes` (other data) of `wrongreaders.py` differs from Linux.
