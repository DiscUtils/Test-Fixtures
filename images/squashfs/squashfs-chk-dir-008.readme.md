# squashfs-chk-dir-008

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 4 inodes, 1 fragment block, an export table.

SQUASHFS-CHK-DIR-008: Entry type 0 (unknown) in an entry: readdir yields DT_UNKNOWN (reader-only).
A reader with the mistake shows the type that the entry says: an unknown one for a file; or takes type 0 for damage.
On this image `entry-type-shown` (other data) and `type-zero-refused` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
