# squashfs-dir-042

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table.

SQUASHFS-DIR-042: Directory listing truncated at the end of the directory table: file_size claims more bytes than the table holds (reader-only field-edit).
Gives the names it could read and reports nothing; no reader is named: Linux shows the same to a user: the names are the same, and Linux only logs the end.
