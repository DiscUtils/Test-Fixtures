# partitions-val-mbr-021

**Facts** (generated from the build log and the tally): a 64 MiB image.

A valid MBR with a disk signature and four empty entries. What a careless reader does with it: takes a table with no used entry as no table: reports an error instead of an empty list with the disk ID. Bytes 446-509 are zero, 55 AA at 510-511, ID bytes 78 56 34 12 at 440.

The right list was read from this disk by Linux and by libblkid, libfdisk, parted.
