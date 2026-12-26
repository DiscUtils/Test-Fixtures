# squashfs-sb-035

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 attribute list.

SQUASHFS-SB-035: xattr_id_table_start set, xattr id table present (table start order: xattr after id table in mksquashfs; boundary of id table next_table).
A reader with the mistake wants the id table to end the volume: refuses it.
On this image `tables-to-end` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
