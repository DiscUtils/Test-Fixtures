# lvm-inv-raid-063

**Facts** (generated from the build log and the tally): a 64 MiB image.

Does not see that the images are 4 MiB short, and reads on into the extent behind them: it holds other bytes. The driver refuses the set.
