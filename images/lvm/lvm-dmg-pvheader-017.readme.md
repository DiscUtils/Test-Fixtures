# lvm-dmg-pvheader-017

**Facts** (generated from the build log and the tally): a 100 MiB image.

The image of its own for LVM-DMG-PVHEADER-017, kept apart from the shared image that held it before, so that a reader that fails it shows nothing about other cases. The case: PV without metadata areas that belongs to a VG (PV_EXT_USED set), attached without the PV that holds the VG metadata.
