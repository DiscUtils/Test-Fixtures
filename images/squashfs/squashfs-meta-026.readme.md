# squashfs-meta-026

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 257 inodes.

SQUASHFS-META-026: Non-final inode-table metadata block shorter than 8192 bytes: inode table stored as three blocks of 4096, 4096 and 32 bytes (reader-only: writers fill every non-final block to 8192).
Takes the next metadata block to be 8194 bytes on: the inode over the end fails; no reader is named: each inode is found by its reference, so the lengths of the blocks before it do not count.
