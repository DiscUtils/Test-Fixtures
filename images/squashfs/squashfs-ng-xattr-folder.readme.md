# squashfs-ng-xattr-folder

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 131072-byte blocks, 13 inodes, 1 fragment block, 7 attribute lists.

One disk for 4 cases, each in the folder /cases/<ID>: gensquashfs from a folder, with a file of attributes.
A reader with the mistake of SQUASHFS-XATTR-070 takes the reference for the value, or loses the prefix.
On this image `xattr-no-prefix` (other data) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-XATTR-071 takes the reference for the value: 8 bytes for 9.
On this image `xattr-ool-ignored` (other data) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-XATTR-073 takes the reference for the value: 8 bytes of it.
On this image `xattr-ool-ignored` (other data) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-XATTR-075 takes the reference for the value: 8 bytes of it.
On this image `xattr-ool-ignored` (other data) of `wrongreaders.py` differs from Linux.
