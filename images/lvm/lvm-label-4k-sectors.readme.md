# lvm-label-4k-sectors

**Facts** (generated from the build log and the tally): a 64 GiB image.

A PV made on a device with logical sectors of 4096 bytes, and the VHDX states that sector size. LVM2 counts label sectors in 512 bytes all the same, so the label is at byte 512, in the middle of the device's first sector. A reader that looks for it in the device's own sector 1 finds the metadata area instead and reports no PV.
