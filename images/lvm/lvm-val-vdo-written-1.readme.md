# lvm-val-vdo-written-1

**Facts** (generated from the build log and the tally): a 16 GiB image.

VDO pools with other settings than the defaults. Deduplicated and compressed blocks make a logical block point into a shared physical one, which a reader has to unpack. One pool was formatted by the kernel instead of `vdoformat`.
