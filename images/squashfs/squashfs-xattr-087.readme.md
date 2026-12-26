# squashfs-xattr-087

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 131072-byte blocks, 515 inodes, 513 attribute lists.

SQUASHFS-XATTR-087: xattr id table with xattr_ids >= 513 and inodes referencing index 511 (last id of the first id metadata block) and 512 (first id of the second block): the index maps through different entries of the xattr id index array.
A reader with the mistake looks for all lists in the first metadata block of the table: the file of index 512 fails.
On this image `xattr-ids-one-block` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
