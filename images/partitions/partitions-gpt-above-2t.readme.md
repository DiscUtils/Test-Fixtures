# partitions-gpt-above-2t

**Facts** (generated from the build log and the tally): a 3 TiB image.

A GPT disk of more than 2^32 sectors, the 0xEE SizeInLBA 0xFFFFFFFF, with a partition above sector 2^32. What a careless reader does with it: takes the disk or usable length from the 0xEE size and cuts off or drops what lies past it, or keeps LBAs in 32 bits: the high partition is missing (it starts past sector 4294967295) or is read at LBA 40960, byte 20971520, where the bytes are 0x5A. UEFI: LBAs are 64 bits (uefi-spec:uefi-2.11.txt:12305); SizeInLBA is 0xFFFFFFFF when the disk is too large for the field (uefi-spec:uefi-2.11.txt:12516-12518).

The right list was read from this disk by Linux and by libblkid, libfdisk, gptfdisk, parted, grub, 7zip, sleuthkit, disktype.
