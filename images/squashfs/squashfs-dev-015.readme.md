# squashfs-dev-015

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes.

SQUASHFS-DEV-015: tar device entry with major/minor from the header fields: sqfstar encoding versus tar2sqfs makedev.
A reader with the mistake reads 8 bits of the minor number: 8:44 for 8:300.
On this image `old-dev` (other data) of `wrongreaders.py` differs from Linux.
