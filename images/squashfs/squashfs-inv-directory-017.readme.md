# squashfs-inv-directory-017

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 1027 inodes, 1 fragment block, an export table.

Break of SQUASHFS-INV-DIRECTORY-017 (A directory index entry's name is the name of the first entry after the header it indexes (size+1 bytes, no NUL).): set diridx:/d:2 +12:4=hex:6e313830. the name is ten lower than the first one behind the header.
A reader with the mistake does not stop at the listing's end: names that lie before the entry's block are the files of e with the same names.
On this image `lookup-past-size` (other data) of `wrongreaders.py` differs from Linux.
