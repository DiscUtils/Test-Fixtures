# squashfs-val-meta-005

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table, 4 attribute lists.

SQUASHFS-VAL-META-005: Xattr key/value metadata blocks stored uncompressed (header bit 15 set) with an out-of-line value whose reference has a nonzero block part, so the value is read from the second or a later stored block of the xattr kv area.
A reader with the mistake looks for every value out of line in the first metadata block: other bytes.
On this image `xattr-value-block-ignored` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
