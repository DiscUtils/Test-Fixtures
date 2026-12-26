# squashfs-sb-052

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, an export table.

SQUASHFS-SB-052: COMP_OPT flag (0x0400) clear while a compressor options block sits at byte 96 (gzip image with a non-default level).
Takes the bytes at 96 for data, as the flag says, and looks for each table behind them; no reader is named: the data is found by its own positions, whatever lies at 96.
