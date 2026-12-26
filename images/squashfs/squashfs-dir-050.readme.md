# squashfs-dir-050

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 2 inodes, an export table.

SQUASHFS-DIR-050: Directory directly under the root whose parent_inode is inodes + 1, not the root's inode number.
Checks the parent against the inode count and refuses the folder; no reader is named: only the number that readdir gives beside a name changes, which stat does not repeat.
