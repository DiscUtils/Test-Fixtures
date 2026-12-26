# squashfs-inv-directory-003

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 22 inodes, 20 fragment blocks, an export table.

Break of SQUASHFS-INV-DIRECTORY-003 (Each directory header, entry and name that the listing walks lies whole inside the directory table's metadata (no run cut off by the end of the table or a bad metadata block).): set dirent:/z size=255.
A reader with the mistake gives z under a name of 256 bytes, of which 255 are the tables behind the listing.
On this image `walks-the-listing` (other data) of `wrongreaders.py` differs from Linux.
