# squashfs-dir-040

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table.

Break of SQUASHFS-INV-DIRECTORY-018 (A directory is not its own descendant: no entry names an inode of a directory above it.): set dirent:/a/f1 offset=128 inode_number=3 type=1. the entry of a file is made to name the root.
Walks into the folder above for ever; no reader is named: the walk is the user's; one folder read once is the same in every reader.
