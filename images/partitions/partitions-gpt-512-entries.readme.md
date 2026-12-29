# partitions-gpt-512-entries

**Facts** (generated from the build log and the tally): a 64 MiB image.

More than 256 entries (e.g. NumberOfPartitionEntries 512; sgdisk -S, sfdisk table-length) with a used entry in a slot above 256 (e.g. 300), lower slots partly unused. What a careless reader does with it: reads a fixed 128 entries (16384 bytes), or holds a table of 256 slots as Linux does or a one-byte partition number: returns only partition 1, or numbers partition 300 wrongly. Entry 300 lies at byte 1024 + 299 * 128 = 39296. linux reads at most DISK_MAX_PARTS - 1 = 255 slots (efi.c:727, core.c:96), so 300 is left out; libfdisk, parted and grub follow the count.

Linux: without /300. Linux reads the first 255 entries of a table. The right list was read from this disk by libblkid, libfdisk, gptfdisk, parted, grub, 7zip, disktype.
