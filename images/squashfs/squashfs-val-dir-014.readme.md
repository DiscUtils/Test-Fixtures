# squashfs-val-dir-014

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 235 inodes, an export table.

SQUASHFS-VAL-DIR-014: Index entry name size field 0 (one-byte name); the stored name has size+1 bytes, no NUL [0 (1-byte name)].
A reader with the mistake takes the size field of a name in the index for its length: reads the index out of step, and lookups fail.
On this image `index-name-size-as-is` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
