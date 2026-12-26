# squashfs-inv-directory-001

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 313 inodes, 1 fragment block, an export table.

Break of SQUASHFS-INV-DIRECTORY-001 (A directory header's count field plus one is at most 256 (SQUASHFS_DIR_COUNT): a run holds 1 to 256 entries, so the stored count is at most 255.): set dirhdr:/d:0 count=256.
A reader with the mistake reads 257 entries where 30 are: what follows is taken apart as names of d.
On this image `run-any-count` (other data) of `wrongreaders.py` differs from Linux.
