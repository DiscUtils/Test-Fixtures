# squashfs-val-super-008

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table, 1 attribute list.

SQUASHFS-VAL-SUPER-008: All four optional tables present (fragment, export, id, xattr) with a 16-byte gap between the end of the fragment index array and the first export metadata block: accepted, since the fragment length check only bounds from above.
A reader with the mistake wants the next table right behind the fragment table: refuses the volume.
On this image `no-gap` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
