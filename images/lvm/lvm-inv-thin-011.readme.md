# lvm-inv-thin-011

**Facts** (generated from the build log and the tally): a 64 MiB image.

Keeps the low 32 bits of the block number of the mapping tree: it finds a tree there in which thin1 and thin2 have each other's mappings. The driver refuses the pool. The reader also leaves out the check of LVM-INV-THIN-027 and LVM-INV-THIN-029, which this break fails too.
