# lvm-inv-cache-006

**Facts** (generated from the build log and the tally): a 128 MiB image.

Goes by the superblock's block size of 16 KiB, though the text says 64 KiB: the cached blocks lie elsewhere, and older bytes of the origin come out. The driver refuses the cache.
