# partitions-gpt-ee-in-slot-4

**Facts** (generated from the build log and the tally): a 64 MiB image.

A protective MBR whose 0xEE entry is in slot 2, 3 or 4, the other three empty. What a careless reader does with it: tests only the first MBR entry for type 0xEE and reports no GPT: returns no partitions. Slot 4 is used so that a reader stopping at any earlier empty slot also fails; slots 2 and 3 are the same form and take the same answer. Linux accepts any of the four slots (efi.c:180). UEFI asks for one partition record as defined and three of zeros, and names no slot (uefi-spec:uefi-2.11.txt:12484-12486, 12498-12500, 12520).

The right list was read from this disk by Linux and by libblkid, libfdisk, gptfdisk, parted, grub, 7zip, sleuthkit, disktype.
