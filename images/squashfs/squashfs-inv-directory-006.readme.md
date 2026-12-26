# squashfs-inv-directory-006

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 32 inodes, 1 fragment block, an export table.

Break of SQUASHFS-INV-DIRECTORY-006 (The header counts agree with the entries stored: each header's count+1 entries follow it, so the next header (or the end of the listing) starts right after them.): set dirhdr:/d:0 count=-1.
Judged: no reader is named: one that gives no names at all, and Linux gives only a part of them without an error: both lose names in silence.
