# lvm-inv-raid-039

**Facts** (generated from the build log and the tally): a 32 MiB image.

Takes no notice of a reshape from two images to three that has not begun: the first 2 MiB lie in the order of two images, and it reads them in that of three. The driver refuses the set.
