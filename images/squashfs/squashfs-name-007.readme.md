# squashfs-name-007

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, an export table.

SQUASHFS-NAME-007: Entry name with an embedded NUL byte (reader-only).
A reader with the mistake ends the name at its 0 byte: another name.
On this image `name-to-nul` (other data) of `wrongreaders.py` differs from Linux.
