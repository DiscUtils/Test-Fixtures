# squashfs-ng-list

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 131072-byte blocks, 13 inodes, 1 fragment block.

One disk for 4 cases, each in the folder /cases/<ID>: gensquashfs from a list.
A reader with the mistake of SQUASHFS-DEV-011 takes the word for major << 20 | minor: 0:1088 for 4:64.
On this image `kernel-dev` (other data) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-DEV-016 reads 8 bits of each number: 44:188 for 300:700.
On this image `old-dev` (other data) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-SYMLINK-009 gives a link one name, whatever is stored.
On this image `nlink-fixed` (other data) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-INODE-026 leaves out the target's last byte.
On this image `link-ends-with-nul` (other data) of `wrongreaders.py` differs from Linux.
