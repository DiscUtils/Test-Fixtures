# lvm-inv-vdo-016-1

**Facts** (generated from the build log and the tally): a 4 GiB image.

The first 4 MiB were overwritten, and only the recovery journal knows the newer blocks. Does not see that a partition occurs twice and the journal's not at all, and shows the older blocks. The driver refuses the volume. The reader also leaves out the check of LVM-INV-VDO-012, which this break fails too.
