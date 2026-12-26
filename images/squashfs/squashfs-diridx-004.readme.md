# squashfs-diridx-004

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 131072-byte blocks, 769 inodes.

SQUASHFS-DIRIDX-004: Index entry index field: byte position of the header inside the whole listing, counting 12-byte headers; first entry 0, later entries the listing positions of their headers, some above 8192; SQUASHFS-DIRIDX-005: Index entry start_block: directory metadata block offset relative to directory_table_start; first entry equals the inode start_block, later ones larger.
A reader with the mistake of SQUASHFS-DIRIDX-004 starts at the index entry above the wanted name: names below it are not found.
On this image `index-too-far` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-DIRIDX-005 looks for the index entry's header in the listing's first block: names of later blocks are not found.
On this image `index-block-ignored` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
