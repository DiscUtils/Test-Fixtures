# squashfs-inv-xattr-016

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 521 inodes, an export table, 520 attribute lists.

Break of SQUASHFS-INV-XATTR-016 (Each xattr id table index entry locates a valid metadata block (header and stream inside the image, uncompressed length 8192 except the last) holding 512 squashfs_xattr_id entries (8192/16); entry n covers ids 512n to 512n+511): set meta:xattr:0 header=0x9ff0.
A reader with the mistake puts the blocks one after the other: the lists from 511 on are each the next one.
On this image `tables-concatenated` (other data) of `wrongreaders.py` differs from Linux.
