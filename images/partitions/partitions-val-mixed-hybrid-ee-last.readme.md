# partitions-val-mixed-hybrid-ee-last

**Facts** (generated from the build log and the tally): a 64 MiB image.

A hybrid MBR read as GPT: a sound GPT whose sector 0 holds a 0xEE entry beside one to three real entries mirroring only some of the GPT partitions, in any slot order, as sgdisk --hybrid and gdisk write it (0xEE first, or last with :EE, covering only the sectors before the first mirrored partition). What a careless reader does with it: requires the protective MBR to hold one 0xEE entry and nothing else (the wording of efi-spec 11.2.2.4 and TN2166), and so finds no GPT; or takes a real entry to mean the disk is MBR, and returns the single mirrored entry (2048, 16384) instead of both GPT partitions. GPT is the table named (rules.md section 7: the GPT's partitions).

The right list was read from this disk by Linux and by libblkid, libfdisk, gptfdisk, parted, grub, 7zip, sleuthkit, disktype.
