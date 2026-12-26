# squashfs-symlink-018

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, an export table.

SQUASHFS-SYMLINK-018: Symlink inode with symlink_size 4097 (one past PAGE_SIZE 4096): stat of the link fails.
A target longer than a memory page of the host: Linux gives an error; no reader is named.
On this image `link-any-length` (other data) of `wrongreaders.py` differs from Linux.
