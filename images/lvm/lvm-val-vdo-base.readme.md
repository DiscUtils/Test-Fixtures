# lvm-val-vdo-base

**Facts** (generated from the build log and the tally): a 6 GiB image.

The smallest useful VDO pool: one volume with unique, repeated, compressible and zero blocks, stopped cleanly. A reader has to walk the block map, unpack compressed fragments and return zeros for the rest.
