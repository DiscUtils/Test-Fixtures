# squashfs-dir-040

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table.

SQUASHFS-DIR-040: Directory cycle: an entry refers to an ancestor directory inode (reader-only field-edit).
Walks into the folder above for ever; no reader is named: the walk is the user's; one folder read once is the same in every reader.
