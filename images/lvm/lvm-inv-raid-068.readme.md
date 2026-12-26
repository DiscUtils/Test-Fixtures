# lvm-inv-raid-068

**Facts** (generated from the build log and the tally): a 32 MiB image.

Goes by a data offset of 4 sectors, which lies inside the bitmap: every chunk of the first image comes from 2 KiB too far. The driver refuses the set.
