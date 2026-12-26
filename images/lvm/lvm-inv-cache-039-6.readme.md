# lvm-inv-cache-039-6

**Facts** (generated from the build log and the tally): a 128 MiB image.

Goes by the 253 entries that the root of the mapping array says it has room for: it looks for the array blocks 8 bytes further on, so every mapping counts for another cache block, and that one holds older bytes of another file. The driver refuses the cache. The reader also leaves out the check of LVM-INV-CACHE-009, which this break fails too.
