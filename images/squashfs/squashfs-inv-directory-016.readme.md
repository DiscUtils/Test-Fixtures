# squashfs-inv-directory-016

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 947 inodes, 1 fragment block, an export table.

Break of SQUASHFS-INV-DIRECTORY-016 (A directory index entry's index field is the byte offset, from the first header of the listing, of a directory header; the values are strictly ascending across entries.): set diridx:/d:0 index=35276 start_block=24582. the first entry gets the higher value, and the block that it lies in.
A reader with the mistake does not stop at the listing's end: names of d are the files of e with the same names.
On this image `lookup-past-size` (other data) of `wrongreaders.py` differs from Linux.
