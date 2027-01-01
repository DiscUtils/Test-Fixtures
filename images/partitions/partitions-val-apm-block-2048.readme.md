# partitions-val-apm-block-2048

**Facts** (generated from the build log and the tally): a 64 MiB image.

A driver descriptor block size larger than 512 (2048 as on CD, 4096): map entries one per block from block 1, start and length counted in those blocks, also on a disk read in 512-byte sectors. What a careless reader does with it: takes the device's sector size or a fixed 512 as the block size: looks for entry N at byte N*512 and finds none, or returns starts and lengths four (eight) times too small. On the default (parted) image bytes 512-4095 hold no map entry, and unscaled values give data1 as (2048, 2048) instead of (16384, 16384).

The right list was read from this disk by Linux and by libblkid, grub, 7zip.
