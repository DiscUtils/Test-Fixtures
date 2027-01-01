# lvm-val-segment-015

**Facts** (generated from the build log and the tally): a 2200 GiB image.

A PV of 2200 GiB with one volume whose extent starts past sector 2^32 and one at the sector that the low 32 bits of that number name. A reader that computes the device sector in 32 bits returns the near volume's bytes for the far one.
