# squashfs-dev-017

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 3 inodes, an export table.

SQUASHFS-DEV-017: block versus char type word decides the node kind; the mode word carries no type bits.
Takes the kind of node from the mode, which holds permissions only: the node fails; no reader is named: every volume has it, so a reader that is wrong here reads none.
