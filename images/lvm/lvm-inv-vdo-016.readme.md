# lvm-inv-vdo-016

**Facts** (generated from the build log and the tally): a 4 GiB image.

The first 4 MiB were overwritten, and only the recovery journal knows the newer blocks. Takes the super block's count of partitions as it stands, which leaves out the journal, and shows the older blocks. The driver refuses the volume. The reader also leaves out the check of LVM-INV-VDO-012, which this break fails too.
