# squashfs-symlink-017

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, an export table.

SQUASHFS-SYMLINK-017: symlink_size 65535 (SQUASHFS_SYMLINK_MAX, tools limit), above the kernel's PAGE_SIZE limit (reader-only, readers differ).
A target longer than a memory page of the host: Linux gives an error; no reader is named.
On this image `link-any-length` (other data) of `wrongreaders.py` differs from Linux.
