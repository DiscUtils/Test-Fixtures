# squashfs-diridx-016

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 258 inodes, an export table.

SQUASHFS-DIRIDX-016: Directory index entry size field 0xFFFFFFFF: size + 1 wraps to 0 and the entry is used with an empty name (reader-only).
No reader is named: Linux goes by the broken index and does not find some names; who reads the listing without the index finds them all, which is the right data.
