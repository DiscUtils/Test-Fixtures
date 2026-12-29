# partitions-apm-inv-apm-011-b0

**Facts** (generated from the build log and the tally): a 64 MiB image.

This does not hold here: no two map entries, the map's own included, have overlapping block ranges. What a careless reader does with it: a reader silently drops or trims partition 2 or 3, so the list is neither an error nor the entries as written.

The right list was read from this disk by Linux and by libblkid, grub, 7zip, sleuthkit, disktype, file.
