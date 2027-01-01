# squashfs-chk-super-016

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, unknown_7, 131072-byte blocks, 5 inodes, 1 fragment block, an export table.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. SQUASHFS-CHK-SUPER-016: set sb compression=7. The mistake it shows: A reader that does not test the compression id against the known compressors opens the volume with a guessed compressor and lists f, g, p and q, or garbage, instead of refusing it.

Check SQUASHFS-CHK-SUPER-016: the superblock compression id is 7, which names no compressor (set sb compression=7); the blocks are gzip as mksquashfs wrote them. Brought back in round 11: an unknown type is a check of its own beside the unknown version of SQUASHFS-CHK-SUPER-011.
A reader with the mistake a reader that does not test the compression id guesses gzip and lists f, g, p and q instead of refusing the volume.
No reader with a mistake is named for it.
