# lvm-integrity-written-1

**Facts** (generated from the build log and the tally): a 600 MiB image.

RAID images on dm-integrity, with every block size and both modes. The data of an image lies in the hidden `_iorig` LV and the tags beside it, so a reader has to see through one more layer to reach the content.
