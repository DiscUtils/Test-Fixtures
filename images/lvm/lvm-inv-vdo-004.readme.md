# lvm-inv-vdo-004

**Facts** (generated from the build log and the tally): a 4 GiB image.

Looks for the super block past the end of the volume, where the geometry block puts it, and finds none. The driver refuses the volume.
