# squashfs-xattr-027

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5001 inodes, an export table, 5000 attribute lists.

SQUASHFS-XATTR-027: xattr id table with many blocks (thousands of ids, several index entries).
A reader with the mistake looks for all lists in the first metadata block of the table: the files from index 512 on fail.
On this image `xattr-ids-one-block` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
