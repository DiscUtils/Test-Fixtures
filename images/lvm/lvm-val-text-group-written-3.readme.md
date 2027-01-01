# lvm-val-text-group-written-3

**Facts** (generated from the build log and the tally): a 100 MiB image.

Text at its limits and in two places: above 64 KiB, in two metadata areas of one PV, and with the flags of a cachevol. A reader with a fixed buffer for the text fails on the large one.
