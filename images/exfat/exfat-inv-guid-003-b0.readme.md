# exfat-inv-guid-003-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: SecondaryCount of an in-use Volume GUID entry is 0. What a careless reader does with it: skips SecondaryCount entries after the GUID entry, finds no allocation bitmap or up-case table and refuses the volume.
