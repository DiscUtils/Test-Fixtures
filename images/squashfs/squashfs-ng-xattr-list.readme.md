# squashfs-ng-xattr-list

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 131072-byte blocks, 10 inodes, 1 fragment block, 5 attribute lists.

One disk for 3 cases, each in the folder /cases/<ID>: gensquashfs from a list, with a file of attributes.
A reader with the mistake of SQUASHFS-XATTR-064 gives no attributes.
On this image `xattr-none` (silent zeros) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-XATTR-066 takes the reference for the value: 8 bytes of it.
On this image `xattr-ool-ignored` (other data) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-XATTR-067 takes the reference for the value: 8 bytes of it.
On this image `xattr-ool-ignored` (other data) of `wrongreaders.py` differs from Linux.
