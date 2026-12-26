# squashfs-sb-020-v2

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table.

SQUASHFS-SB-020: a flag contradicting the content: NO_FRAG set with fragments > 0, or EXPORT set with lookup_table_start = -1, or EXPORT clear with an export table present; the kernel acts on the start fields and counts, not on the flags.
A reader with the mistake goes by the flags: the tails or the handles are missing, or refuses the volume.
On this image `export-by-flag` (silent zeros) of `wrongreaders.py` differs from Linux.
