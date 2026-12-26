# squashfs-dir-039

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 4 inodes, 1 fragment block, an export table.

SQUASHFS-DIR-039: Header inode_number not the first entry's number (reader-only variant): entry deltas are relative to the header whatever it is.
Gives the entries the header's number and those behind it, in order: each number is wrong; no reader is named: only the number that readdir gives beside a name changes, which stat does not repeat.
