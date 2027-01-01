# squashfs-grd-frag-016

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 5 inodes, 1 fragment block, an export table.

Break of SQUASHFS-GRD-FRAG-016 (When the fragment count is non-zero it does not exceed the inode count (every fragment is used by at least one file inode)): set sb fragments=400.
A reader with the mistake reads all 400 entries before it uses one: every file with a fragment fails.
On this image `fragments-all-read` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
