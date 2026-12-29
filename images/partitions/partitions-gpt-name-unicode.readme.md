# partitions-gpt-name-unicode

**Facts** (generated from the build log and the tally): a 64 MiB image.

A name with characters outside ASCII: BMP ones with non-zero high bytes (e.g. accented Latin, CJK) and one outside the BMP (a surrogate pair). What a careless reader does with it: reads the units as ASCII or single bytes, keeps only the low byte or 7 bits of each, or decodes each surrogate on its own: returns a wrong name on entry 1.

The right list was read from this disk by Linux and by libblkid, libfdisk, parted, grub, 7zip, sleuthkit, disktype.
