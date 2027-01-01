# lvm-dmg-raid-063

**Facts** (generated from the build log and the tally): a 200 MiB image.

The image of its own for LVM-DMG-RAID-063, kept apart from the shared image that held it before, so that a reader that fails it shows nothing about other cases. The case: raid LV removing stripes, cut after the first commit of lvconvert --stripes and its reload, before the second commit: segment type suffix +RESHAPE_DELTA_DISKS_MINUS on the dropped data image and RESHAPE_ACTIVE in the superblocks.
