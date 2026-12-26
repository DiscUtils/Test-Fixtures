# lvm-inv-thin-008

**Facts** (generated from the build log and the tally): a 64 MiB image.

Goes by the superblock's block size of 32 KiB, which is less than a pool can have: the mapped blocks lie elsewhere. The driver refuses the pool.
