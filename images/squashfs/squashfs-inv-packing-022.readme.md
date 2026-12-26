# squashfs-inv-packing-022

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 201 inodes, an export table.

Break of SQUASHFS-INV-PACKING-022 (The blocks of one metadata table are contiguous: each block starts right after the previous block's stored bytes, so a stream offset (block start, offset) walks the whole table): set meta:inode:0 header=0x9ffe.
A reader with the mistake goes to the block's real end, two bytes on: what lies across the border lacks two bytes.
On this image `raw-blocks-are-full` (other data) of `wrongreaders.py` differs from Linux.
