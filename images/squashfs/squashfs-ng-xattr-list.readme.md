# squashfs-ng-xattr-list

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, 2 attribute lists.

One disk for 1 case, each in the folder /cases/<ID>: gensquashfs from a list, with a file of attributes.
A reader with the mistake takes the reference for the value: 8 bytes of it.
On this image `xattr-ool-ignored` (other data) of `wrongreaders.py` differs from Linux.
