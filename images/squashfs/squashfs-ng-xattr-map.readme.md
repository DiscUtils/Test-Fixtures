# squashfs-ng-xattr-map

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 131072-byte blocks, 9 inodes, 1 fragment block, 5 attribute lists.

One disk for 2 cases, each in the folder /cases/<ID>: gensquashfs from a folder, with attribute values in hex.
A reader with the mistake of SQUASHFS-XATTR-015 takes the reference for the value: 8 bytes of it.
On this image `xattr-ool-ignored` (other data) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-XATTR-017 takes the reference for the value: 8 bytes of it.
On this image `xattr-ool-ignored` (other data) of `wrongreaders.py` differs from Linux.
