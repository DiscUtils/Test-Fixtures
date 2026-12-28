# squashfs-inv-xattr-011-b1

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table, 2 attribute lists.

Break of SQUASHFS-INV-XATTR-011 (Every xattr value record (a 4-byte vsize word, then vsize value bytes) lies fully inside the xattr key-value area: vsize does not carry the value past the end of the xattr metadata stream. Exception: a name of more than 65535 bytes, whose 16-bit size has wrapped and the vsize read from name bytes runs past the stream): set xool:/f:0 vsize=0x40000000. the size of a value that is stored out of line.
A reader with the mistake gives a value that is all of the table behind it.
On this image `ool-size-any` (other data) of `wrongreaders.py` differs from Linux.
