# partitions-gpt-attributes-high

**Facts** (generated from the build log and the tally): a 64 MiB image.

Attributes with bits set in both halves (bit 0, and type-specific bits 48-63 including 60, 62, 63; Windows read-only, hidden, no-automount) on an otherwise ordinary partition. What a careless reader does with it: reads the attributes as 32 bits or as a signed value, or leaves out a partition marked hidden or read-only. On this image partition 2 then has attributes 0x0000000000000001 or a negative number, or is missing. Linux never reads the field: both partitions are listed and no attribute is reported.

The right list was read from this disk by Linux and by libblkid, libfdisk, gptfdisk, parted, grub, 7zip, sleuthkit, disktype.
