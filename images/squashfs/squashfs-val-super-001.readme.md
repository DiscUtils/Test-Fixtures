# squashfs-val-super-001

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table.

SQUASHFS-VAL-SUPER-001: a flag contradicting the content: NO_FRAG set with fragments > 0, or EXPORT set with lookup_table_start = -1, or EXPORT clear with an export table present; the kernel acts on the start fields and counts, not on the flags.
A reader with the mistake goes by the flags: the tails or the handles are missing, or refuses the volume.
On this image `fragments-by-flag` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
