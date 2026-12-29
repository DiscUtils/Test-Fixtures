# partitions-gpt-inv-gpt-019-b0

**Facts** (generated from the build log and the tally): a 64 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. PARTITIONS-INV-GPT-019: 131071+0=00x512 1+0=00x512. The mistake it shows: Falls back to the MBR and returns the 0xEE entry as one partition 1 (LBA 1, 131071 sectors) of type 0xEE.

This does not hold here: a disk whose MBR holds a 0xEE entry has a valid GPT header at LBA 1 or at the last LBA. What a careless reader does with it: falls back to the MBR and returns the 0xEE entry as one partition 1 (LBA 1, 131071 sectors) of type 0xEE.

Linux and libblkid, gptfdisk, parted, sleuthkit, disktype find no such table on this disk, as expected.
