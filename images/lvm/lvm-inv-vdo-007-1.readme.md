# lvm-inv-vdo-007-1

**Facts** (generated from the build log and the tally): a 4 GiB image.

Does not check the version of the super block: the volume is read. The driver refuses it. The reader also leaves out the check of LVM-INV-VDO-005, which this break fails too.
