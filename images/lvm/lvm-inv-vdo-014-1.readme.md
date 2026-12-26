# lvm-inv-vdo-014-1

**Facts** (generated from the build log and the tally): a 4 GiB image.

The first 4 MiB were overwritten, and only the recovery journal knows the newer blocks. Takes 3 for the size of the journal, which is no power of two, finds most of its blocks out of place, does not replay them and shows the older blocks. The driver refuses the volume.
