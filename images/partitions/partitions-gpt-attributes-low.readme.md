# partitions-gpt-attributes-low

**Facts** (generated from the build log and the tally): a 64 MiB image.

Attribute bit 1 set (named NoBlockIOProtocol by util-linux) or an undefined bit between 2 and 47 set. What a careless reader does with it: treats the bit as making the entry unusable (as firmware does for bit 1) and leaves the partition out: on this image only partition 2 comes out. Linux never reads the attributes and lists both. Bit 1 tells firmware not to produce a block device (uefi-spec:uefi-2.11.txt:12821); it does not remove the partition for an operating system reader.

The right list was read from this disk by Linux and by libblkid, gptfdisk, parted, grub, 7zip, sleuthkit, disktype.
