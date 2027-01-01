# btrfs-val-log-020

**Facts** (generated from the build log and the tally): a 256 MiB image.

A log that names the entries of a folder by their hash too, as kernels before 5.15 wrote it. What a careless reader does with it: Knows the entries by index only, and passes over the hashed ones or stops at them: `b` is still there, `e` is not. Right: `a`, `c` and `e`.
