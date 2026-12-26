# squashfs-frag-009

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, 1 fragment block, an export table.

SQUASHFS-FRAG-009: Fragment entry with a nonzero unused field (writers write 0; the reader ignores it).
A reader with the mistake takes the unused word for damage: the files of that fragment fail.
On this image `fragment-unused-checked` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
