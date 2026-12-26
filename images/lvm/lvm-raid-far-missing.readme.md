# lvm-raid-far-missing

**Facts** (generated from the build log and the tally): a 100 MiB image.

A far and an offset raid10 of four images that have lost their second PV, which is a blank disk. Image 1 of each is gone, so its chunks come from the second copy, and which image holds that copy depends on the size of the far set: two images for the far volume, all four for the offset one. A reader that assumes one of the two for both takes chunks from the wrong image.
