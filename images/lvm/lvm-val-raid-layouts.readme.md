# lvm-val-raid-layouts

**Facts** (generated from the build log and the tally): a 100 MiB image.

A reader that joins RAID images itself has to place data and parity exactly as each layout says. This image has one volume per layout lvm2 can create, all in sync and full of distinct data, so a wrong rotation or parity position shows as a wrong content hash.
