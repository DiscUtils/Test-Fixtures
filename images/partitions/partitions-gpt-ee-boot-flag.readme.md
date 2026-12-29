# partitions-gpt-ee-boot-flag

**Facts** (generated from the build log and the tally): a 64 MiB image.

The 0xEE entry carries the boot flag 0x80, as parted's pmbr_boot flag writes it. What a careless reader does with it: requires a zero boot indicator, rejects the protective MBR and returns no partitions. UEFI says to set the boot indicator to 0x00, leaves the behaviour of non-UEFI systems on another value undefined and says it must be ignored by UEFI implementations (uefi-spec:uefi-2.11.txt:12505-12508); writers in scope set it, so it is a case. Linux does not read the field (efi.c:140); the other programs recognise the GPT too.

The right list was read from this disk by Linux and by libblkid, libfdisk, gptfdisk, parted, grub, 7zip, sleuthkit, disktype.
