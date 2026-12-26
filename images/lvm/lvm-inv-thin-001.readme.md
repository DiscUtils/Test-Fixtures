# lvm-inv-thin-001

**Facts** (generated from the build log and the tally): a 128 MiB image.

Does not compare the pool's transaction number with the text's: the thin volume is read through the older mapping and its first 256 KiB come out as the older bytes. The driver refuses the pool.
