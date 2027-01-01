# partitions-val-mbr-002

**Facts** (generated from the build log and the tally): a 64 MiB image.

An extended partition of type 0x0F (BIOS INT 13h extensions) in the MBR with logical partitions, its links typed 0x05, not the outer type. What a careless reader does with it: knows only 0x05 as extended (returns a partition of type 0x0F and no logicals) or requires links to have the outer type (returns partition 5 only). sfdisk writes every link with type 0x05 whatever the outer type (util-linux dos.c:1290). The outer type 0x85, which the stub also named, is the form of PARTITIONS-VAL-MBR-002.

The right list was read from this disk by Linux and by libblkid, libfdisk, parted, grub, 7zip, sleuthkit, disktype.
