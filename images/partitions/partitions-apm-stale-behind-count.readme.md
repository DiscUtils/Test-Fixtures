# partitions-apm-stale-behind-count

**Facts** (generated from the build log and the tally): a 64 MiB image.

The map partition is larger than the entry count (empty or stale blocks, some still with the PM signature, after the last counted entry). What a careless reader does with it: takes the map partition's block count, or reads until a signature is missing, as the number of entries: lists extra stale or empty partitions. On the field-edit image the first returns 63 places (with the stale one at 5) and the second returns a fifth partition at 32768 lying inside the free entry. On the writer route only the first differs. Linux reads the count of entry 1.

The right list was read from this disk by Linux and by libblkid, grub, 7zip, sleuthkit, disktype, file.
