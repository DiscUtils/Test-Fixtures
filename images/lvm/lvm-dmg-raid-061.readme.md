# lvm-dmg-raid-061

**Facts** (generated from the build log and the tally): a 200 MiB image.

The image of its own for LVM-DMG-RAID-061, kept apart from the shared image that held it before, so that a reader that fails it shows nothing about other cases. The case: raid4/5/6 LV with array_resync_offset below MaxSector in the freshest dm-raid superblock and one image absent (dirty degraded).
