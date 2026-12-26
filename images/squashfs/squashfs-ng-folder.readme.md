# squashfs-ng-folder

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 4096-byte blocks, 26 inodes, 1 fragment block.

One disk for 5 cases, each in the folder /cases/<ID>: gensquashfs from a folder.
A reader with the mistake of SQUASHFS-DUP-003 looks for each file's blocks behind those of the file before: other bytes.
On this image `start-ignored` (other data) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-DUP-009 looks for each file's blocks behind those of the file before: other bytes.
On this image `start-ignored` (other data) of `wrongreaders.py` differs from Linux.
A reader with the mistake of SQUASHFS-DUP-021 gives a hole a place among the stored blocks: the data behind it is wrong.
On this image `hole-takes-room` (other data) and `start-ignored` (refuses what Linux reads) of `wrongreaders.py` differs from Linux.
SQUASHFS-INODE-011: Gives all entries the header's inode number; no reader is named: only the number that readdir gives beside a name changes, which stat does not repeat.
SQUASHFS-INODE-031: Wants the type bits in the mode: every inode fails; no reader is named: every volume has it, so a reader that is wrong here reads none.
