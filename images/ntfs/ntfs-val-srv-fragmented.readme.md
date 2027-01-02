# ntfs-val-srv-fragmented

**Facts** (generated from the build log and the tally): an image.

A volume whose free space was single clusters when the files were written. Everything that grows there gets a run list too long for its record: a compressed file and the index of a folder. A defragmenter's call (FSCTL_MOVE_FILE) made the free space so, which is quicker than writing and deleting thousands of files.
