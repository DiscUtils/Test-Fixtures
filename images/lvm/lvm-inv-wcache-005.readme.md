# lvm-inv-wcache-005

**Facts** (generated from the build log and the tally): a 256 MiB image.

Takes magic 0 for a cache that was never formatted, though the version is 1, and reads the origin: its first 64 KiB are the older bytes. The driver refuses the volume. The reader also leaves out the check of LVM-INV-WCACHE-006, which this break fails too.
