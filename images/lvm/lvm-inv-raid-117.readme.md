# lvm-inv-raid-117

**Facts** (generated from the build log and the tally): a 32 MiB image.

A raid10 whose superblocks name a layout of one copy (near 1, far 1) while the volume was written and is read as a mirror of two. The driver refuses the volume. A reader that takes the layout from the superblock without checking the counts maps the images as plain stripes and returns other data from the second chunk on.
