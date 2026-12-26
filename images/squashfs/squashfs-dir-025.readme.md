# squashfs-dir-025

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 4 inodes.

SQUASHFS-DIR-025: Header count claims more entries than file_size covers (reader-only, truncated form): readdir stops via metadata read, not at file_size.
Stops at file_size inside the header's entries, and says nothing of the count that is wrong; no reader is named: Linux shows the same to a user: the names are the same, and Linux only logs the count.
