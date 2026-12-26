# squashfs-inv-xattr-013

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table, 2 attribute lists.

Break of SQUASHFS-INV-XATTR-013 (the value record of an out-of-line entry (type bit 0x100) holds, after its 4-byte vsize word, the 8-byte reference to the value): bytes raw:1017 1a00000034353637; set xattr:/f:0 type=|0x100. the value's first four bytes are the place of the value of g.
A reader with the mistake keeps 32 bits of what it takes for a reference: f has the value of g.
On this image `references-32` (other data) of `wrongreaders.py` differs from Linux.
