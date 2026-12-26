# squashfs-export-001

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 6 inodes, 1 fragment block, an export table.

SQUASHFS-EXPORT-001: export table present (EXPORT set): one u64 inode reference per inode number, indexed by number-1; SQUASHFS-EXPORT-007: export index array ends exactly at the next table (next_table - lookup_table_start == index bytes); position relative to id and xattr tables per writer.
A reader with the mistake of SQUASHFS-EXPORT-001 counts the entries from 0: each handle opens the next inode.
On this image `export-from-zero` (other data) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-EXPORT-007 counts the entries from 0: each handle opens the next inode.
On this image `export-from-zero` (other data) of `wrongreaders.py` differs from Linux.
