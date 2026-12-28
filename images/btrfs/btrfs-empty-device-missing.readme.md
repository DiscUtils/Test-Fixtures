# btrfs-empty-device-missing

**Facts** (generated from the build log and the tally): a 256 MiB image.

A volume whose second device holds nothing and is not there. What a careless reader does with it: Refuses the volume because its profile allows no missing device. Right: every file, as no chunk lies on the missing one.
