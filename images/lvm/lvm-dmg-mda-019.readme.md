# lvm-dmg-mda-019

**Facts** (generated from the build log and the tally): a 100 MiB image.

The image of its own for LVM-DMG-MDA-019, kept apart from the shared image that held it before, so that a reader that fails it shows nothing about other cases. The case: pvchange --uuid cut between the label write and the VG text commit: the pv_header holds the new uuid, the VG text the old id.
