# squashfs-sb-037

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 131072-byte blocks, 3 inodes.

SQUASHFS-SB-037: Image written by gensquashfs or tar2sqfs: superblock initialised by sqfs_super_init (flags NO_FRAGMENTS, NO_XATTRS, NO_DUPLICATES before the writer sets its own), export_table_start 0xFFFFFFFFFFFFFFFF unless --exportable.
A reader with the mistake wants an export table: refuses the volume.
On this image `export-wanted` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
