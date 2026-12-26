# squashfs-export-004

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 1024 inodes, 1 fragment block, an export table.

SQUASHFS-EXPORT-004: export table with inodes=1024 (exactly fills one 8192-byte metadata block of u64): one index word, boundary; SQUASHFS-SB-042: inodes count exactly 1024 (one full lookup block) and 1025 (spills into a second).
A reader with the mistake of SQUASHFS-EXPORT-004 counts the entries from 0: each handle opens the next inode.
On this image `export-from-zero` (other data) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-SB-042 counts the entries from 0: each handle opens the next inode.
On this image `export-from-zero` (other data) of `wrongreaders.py` differs from Linux.
