# squashfs-val-file-002

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 4 inodes.

SQUASHFS-VAL-FILE-002: image with no fragments, no export table and no xattrs: the three table starts are 0xFFFFFFFFFFFFFFFF and files have fragment 0xFFFFFFFF with an unused offset.
A reader with the mistake reads a table at start -1, or uses the fragment offset although there is no fragment, and refuses the volume or the files.
On this image `fragment-none-used` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
