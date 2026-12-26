# squashfs-dir-014-v1

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 32772 inodes, 7 fragment blocks, an export table.

SQUASHFS-DIR-014: Run split by inode-number distance: difference 32767 and -32768 stay in one run (mksquashfs); one past either starts a new header [N=32767].
Reads the difference as unsigned: inode numbers 65536 too high; no reader is named: only the number that readdir gives beside a name changes, which stat does not repeat.
