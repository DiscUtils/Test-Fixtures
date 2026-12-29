# partitions-gpt-empty

**Facts** (generated from the build log and the tally): a 64 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. PARTITIONS-GPT-026: partitions:gpt.copy=primary & !partitions:gpt.used. The mistake it shows: Takes an empty list as "no GPT" and returns an error, or falls back to the MBR and returns the 0xEE entry as partition 1 (start 1, length 131071). Zero entries in use is allowed (uefi-spec:uefi-2.11.txt:12584). linux returns a found GPT with no partitions and does not ask the MBR parser (efi.c:727); libblkid: a GPT with no partitions. The rule of two filled partitions cannot apply to an empty table.

A valid table with no used entry: all entries zero, sound headers and CRCs, behind a protective MBR. What a careless reader does with it: takes an empty list as "no GPT" and returns an error, or falls back to the MBR and returns the 0xEE entry as partition 1 (start 1, length 131071). Zero entries in use is allowed (uefi-spec:uefi-2.11.txt:12584). linux returns a found GPT with no partitions and does not ask the MBR parser (efi.c:727); libblkid: a GPT with no partitions. The rule of two filled partitions cannot apply to an empty table.

The right list was read from this disk by Linux and by libblkid, libfdisk, gptfdisk, parted, 7zip, sleuthkit, disktype.
