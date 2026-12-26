# squashfs-xattr-060-v2

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, xz, 131072-byte blocks, 2 inodes, 1 fragment block, 1 attribute list.

SQUASHFS-XATTR-060: xattr list whose entries cross a metadata block boundary (entry header, name or value straddles two 8192-byte blocks); SQUASHFS-XATTR-061: xattr table with a single small metadata block versus several blocks [value].
A reader with the mistake of SQUASHFS-XATTR-060 reads an entry from one metadata block only: the list fails.
On this image `no-crossing` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-XATTR-061 looks for every list in the first metadata block: another file's attributes, or none.
On this image `xattrs-in-one-block` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
