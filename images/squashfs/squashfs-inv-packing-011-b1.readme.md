# squashfs-inv-packing-011-b1

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 3 inodes, 2 fragment blocks, an export table.

Break of SQUASHFS-INV-PACKING-011 (A stored block (metadata, data, fragment or table block) ends at or before bytes_used and inside the file): set frag:0 start_block=4294970392. the low half names the other fragment block.
A reader with the mistake keeps 32 bits of the fragment block's place: a holds the data of s.
On this image `fragment-32` (other data) of `wrongreaders.py` differs from Linux.
