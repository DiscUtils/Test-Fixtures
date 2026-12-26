# lvm-inv-wcache-005-1

**Facts** (generated from the build log and the tally): a 256 MiB image.

Goes on although the superblock has a magic and version 0. The driver refuses the volume. The reader also leaves out the check of LVM-INV-WCACHE-006, which this break fails too.
