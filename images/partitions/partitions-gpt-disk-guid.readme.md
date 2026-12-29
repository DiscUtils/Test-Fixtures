# partitions-gpt-disk-guid

**Facts** (generated from the build log and the tally): a 64 MiB image.

A disk GUID in the header whose first three fields are stored little-endian and the last two as bytes (all 16 bytes distinct). What a careless reader does with it: formats the 16 bytes in stored order (all big-endian): returns a wrong disk ID, here 33221100-5544-7766-8899-AABBCCDDEEFF instead of 00112233-4455-6677-8899-AABBCCDDEEFF. UEFI defines the field as a GUID identifying the disk (uefi-spec:uefi-2.11.txt:12565-12566, 12696); the lines read do not state the byte order, which is taken from the programs.

The right list was read from this disk by Linux and by libblkid, libfdisk, gptfdisk, parted, grub, 7zip, sleuthkit, disktype.
