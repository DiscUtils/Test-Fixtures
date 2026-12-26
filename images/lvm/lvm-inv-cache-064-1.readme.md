# lvm-inv-cache-064-1

**Facts** (generated from the build log and the tally): a 128 MiB image.

Takes 0 for the root of an array that is empty: nothing is cached, and older bytes of the origin come out. The driver refuses the cache. The reader also leaves out the check of LVM-INV-CACHE-009 and LVM-INV-CACHE-045 and LVM-INV-CACHE-081, which this break fails too.
