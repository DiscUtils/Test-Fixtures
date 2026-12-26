# lvm-inv-vdo-166

**Facts** (generated from the build log and the tally): a 4 GiB image.

The first 4 MiB were overwritten, and only the recovery journal knows the newer blocks. Replays the blocks after one that is not full. The driver stops there, and the blocks from there on are older.
