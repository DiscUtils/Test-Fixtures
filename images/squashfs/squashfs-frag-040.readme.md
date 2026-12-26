# squashfs-frag-040

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, 1 fragment block, an export table.

SQUASHFS-FRAG-040: ALWAYS_FRAG (bit 5) clear, yet a file larger than one block stores its tail in a fragment, beside a file of the same size whose tail is a short last data block.
A reader with the mistake expects every tail in one place, all in fragments or all in blocks: one of the two files is wrong.
On this image `tail-dropped` (silent zeros) and `tail-block-lost` (silent zeros) of `wrongreaders.py` differs from Linux.
