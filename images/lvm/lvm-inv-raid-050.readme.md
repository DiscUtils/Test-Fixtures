# lvm-inv-raid-050

**Facts** (generated from the build log and the tally): a 64 MiB image.

Does not see that the first image has no superblock, as one that was put in and never rebuilt: its first 64 KiB are older bytes. The driver refuses the set.
