# lvm-inv-wcache-009

**Facts** (generated from the build log and the tally): a 256 MiB image.

Finds no room for that many entries and takes the cache for empty: the origin's first 64 KiB are the older bytes. The driver refuses the volume. The reader also leaves out the check of LVM-INV-WCACHE-008, which this break fails too.
