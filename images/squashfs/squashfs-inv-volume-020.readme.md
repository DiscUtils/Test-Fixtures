# squashfs-inv-volume-020

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 0 inodes, 1 fragment block.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. SQUASHFS-INV-VOLUME-020: set sb inodes=0. The mistake it shows: crashes, or writes outside its memory: a table of inodes with the superblock's count as its size has no room (unsquashfs, behind its own test). A reader that does not need the count and gives the true files is the lenient one. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of SQUASHFS-INV-VOLUME-020 (inodes is non-zero, and the export table holds one entry per inode (the table is sized from inodes). Exception: a gensquashfs or tar2sqfs image cut off before the final superblock write stores inodes 0 (SQUASHFS-SB-061)): set sb inodes=0.
Judged: no reader is named: a table of inodes with the superblock's count as its size has no room (unsquashfs, behind its own test): a crash or a write outside, which the model of a reader cannot show.
