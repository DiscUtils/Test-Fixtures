# lvm-chk-label-005

**Facts** (generated from the build log and the tally): a 64 MiB image.

Sector 0 has a copy of the PV's label whose id is not LABELONE; it leads to a text in the bootloader area in which the names lv0 and lv1 are exchanged. lvm2 takes any sector with the type LVM2 001, so it goes by that text. A reader that asks for the id takes the label in sector 1 and gives both volumes their own bytes, which is right too.
