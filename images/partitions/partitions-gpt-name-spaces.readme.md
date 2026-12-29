# partitions-gpt-name-spaces

**Facts** (generated from the build log and the tally): a 64 MiB image.

A name that ends in spaces. What a careless reader does with it: trims white space (libblkid does) and returns `root` instead of the stored `root` followed by two spaces.

Linux: /1 without the two spaces at the end of its name. Libblkid cuts them off; partitions:kernel_name has them. The right list was read from this disk by Linux and by libfdisk, gptfdisk, parted, grub, 7zip, sleuthkit, disktype.
