# lvm-sparse-large

**Facts** (generated from the build log and the tally): a 20 GiB image.

A thin pool whose metadata LV, of 16500 MiB, is larger than the kernel can use and was not cropped by lvm2. Linux uses 4161600 blocks of it, says so at every load, and the data of the thin volume is whole. A reader that refuses the pool for its size fails on a sound volume.

The disk is sparse: the metadata LV was not zeroed (`allocation/zero_metadata=0`) and holds only what the kernel wrote.
