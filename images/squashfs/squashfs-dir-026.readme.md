# squashfs-dir-026

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 1 inodes, an export table.

SQUASHFS-DIR-026: Empty root directory (root inode a basic directory with no entries): image of an empty tree; SQUASHFS-EXPORT-003: export table with inodes=1: one entry, one index word; SQUASHFS-INODE-009: inode number 1 (first number; tiny image); SQUASHFS-SB-021: inode count 1: only the root directory (an image of an empty tree); SQUASHFS-SB-028: root inode reference block 0 offset 0 (root inode first in the inode table).
A reader with the mistake of SQUASHFS-DIR-026 reads a header from an empty folder too: an error, or names that are not there.
On this image `header-at-least` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-EXPORT-003 counts the entries from 0: the only handle fails.
On this image `export-from-zero` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
SQUASHFS-INODE-009: Makes the root its own parent: another number for its ..; no reader is named: only the number that readdir gives beside a name changes, which stat does not repeat.
A reader with the mistake of SQUASHFS-SB-021 reads a header from an empty root too: an error for a volume that holds nothing.
On this image `header-at-least` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
SQUASHFS-SB-028: Takes the inode of the highest number, or the last of the table, for the root: another folder; no reader is named: the root is the only inode, so every way to find it is right.
