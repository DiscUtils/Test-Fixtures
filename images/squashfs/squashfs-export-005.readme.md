# squashfs-export-005

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 1025 inodes, 1 fragment block, an export table.

SQUASHFS-EXPORT-005: export table with inodes=1025 (spills into a second metadata block): two index words; SQUASHFS-SB-042: inodes count exactly 1024 (one full lookup block) and 1025 (spills into a second).
A reader with the mistake of SQUASHFS-EXPORT-005 looks for all entries in the first metadata block: handle 1025 fails.
On this image `export-one-block` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-SB-042 counts the entries from 0: each handle opens the next inode.
On this image `export-from-zero` (other data) and `export-one-block` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
