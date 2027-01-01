# lvm-val-vdo-069

**Facts** (generated from the build log and the tally): a 4 GiB image.

The boolean use_kernel_format of the vdo-pool segment is written as 2, where lvm2 writes 1. The kernel reader reads the volume (readers.tsv). A parser that takes a boolean only as 0 or 1 refuses the segment, or takes 2 for off.
