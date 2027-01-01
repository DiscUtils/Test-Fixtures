# btrfs-grd-dir-020

**Facts** (generated from the build log and the tally): a 128 MiB image.

The file ab of /d is renamed to the two bytes .. in all three places that hold a name (DIR_ITEM with the key of the new hash, DIR_INDEX and INODE_REF). It is the one disk with the name of a parent folder as a file name: the driver and its checker accept it, and a reader that treats the entry as the parent folder is the mistake it shows.
