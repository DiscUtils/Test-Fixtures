# btrfs-val-chunk-011

**Facts** (generated from the build log and the tally): a 128 MiB image.

Fifty-eight devices, and a system chunk with a stripe on each: its entry nearly fills the super block's array. What a careless reader does with it: Has room for fewer stripes or a shorter entry and does not open the volume. Right: every file.
