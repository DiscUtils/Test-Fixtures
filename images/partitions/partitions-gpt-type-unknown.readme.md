# partitions-gpt-type-unknown

**Facts** (generated from the build log and the tally): a 64 MiB image.

A used entry with a type GUID the reader has no name for (a vendor-made GUID). What a careless reader does with it: lists only types it knows and leaves partition 2 out, or returns a mapped or blank type in place of the GUID 8A7B6C5D-4E3F-4211-9A0B-1C2D3E4F5A6B. linux lists any non-zero type GUID and does not report the type (only Linux RAID sets a flag, efi.c:740), so the type is checked against the table's bytes, not against the kernel. `sgdisk -t 2:<GUID>` writes the same form.

The right list was read from this disk by Linux and by libblkid, libfdisk, gptfdisk, parted, grub, 7zip, sleuthkit, disktype.
