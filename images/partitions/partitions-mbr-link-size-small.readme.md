# partitions-mbr-link-size-small

**Facts** (generated from the build log and the tally): a 64 MiB image.

Link entry whose size does not cover exactly the next EBR and its data (too small or larger than the rest of the extended partition). What a careless reader does with it: validates or clips the next logical by the link's size: partition 6 cut short or missing. linux, parted and grub take start and length from the data entry. libblkid stops at a link that runs past the extended partition (the field-edit route), so it loses partition 6 there; it is not affected by the too-small size. Reorder behaviour is from traces/sfdisk.md:78-83; the resulting layout is computed, not run.

The right list was read from this disk by Linux and by libblkid, libfdisk, parted, grub, sleuthkit, disktype.
