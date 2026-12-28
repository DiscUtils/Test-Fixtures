# lvm-vdo-slab-sizes

**Facts** (generated from the build log and the tally): a 12 GiB image.

Pools with two slab sizes and with settings other than the defaults. The slab size decides where the data blocks begin. One pool has a minimum I/O size of 512 bytes, which changes nothing on the disk: a reader that takes it for the block size finds no structure.
