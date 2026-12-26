# lvm-raid-reshape-cut

**Facts** (generated from the build log and the tally): a 100 MiB image.

lvconvert was adding a fourth stripe to this RAID5 and stopped after it had written the text, before the kernel began. The text already names the new image and counts five; the superblocks still say four, the new image is empty, and the data starts 1 MiB into each image. The volume has its old size and its old order of chunks.
