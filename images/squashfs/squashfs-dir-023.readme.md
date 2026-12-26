# squashfs-dir-023

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 202 inodes, an export table.

SQUASHFS-DIR-023: Listing with several runs, later runs beginning in a later metadata block than the inode's start_block; readdir position continues across runs.
A reader with the mistake reads the first header's entries only: names are missing.
On this image `one-header` (other data) of `wrongreaders.py` differs from Linux.
