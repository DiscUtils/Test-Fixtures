# lvm-val-pvheader-015

**Facts** (generated from the build log and the tally): a 1536 KiB image.

A PV of less than 2 MiB, which lvm2 skips unless `devices/pv_min_size` is lowered. The data is whole for a reader without such a limit.
