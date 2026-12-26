# squashfs-comp-008-v3

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 131072-byte blocks, 43 inodes, 1 fragment block, an export table.

SQUASHFS-COMP-008: SQUASHFS_COMP_OPT flag set and options stored as one metadata block directly after the superblock (2-byte header, bit 15 set = uncompressed, length = struct size); SQUASHFS-COMP-012: xz dictionary_size smaller than block size (mksquashfs -Xdict-size 50%) [xz].
A reader with the mistake of SQUASHFS-COMP-008 expects data or a table right behind the superblock: refuses the options block.
On this image `options-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-COMP-012 takes the block size for the only dictionary size: refuses the volume.
On this image `dictionary-is-block` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
