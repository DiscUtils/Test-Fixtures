# squashfs-xattr-060-v1

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 131072-byte blocks, 2 inodes, 1 fragment block, 1 attribute list.

SQUASHFS-XATTR-060: xattr list whose entries cross a metadata block boundary (entry header, name or value straddles two 8192-byte blocks) [name].
A reader with the mistake reads an entry from one metadata block only: the list fails.
On this image `no-crossing` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
