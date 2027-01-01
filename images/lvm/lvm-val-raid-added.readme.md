# lvm-val-raid-added

**Facts** (generated from the build log and the tally): a 100 MiB image.

Raid sets that are not in the state a clean stop leaves: wrong parity, a leg that is not recovered to its end, superblocks of another level. The data can be read from all three, but not from every leg.
