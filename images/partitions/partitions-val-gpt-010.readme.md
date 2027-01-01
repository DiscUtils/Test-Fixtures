# partitions-val-gpt-010

**Facts** (generated from the build log and the tally): a 64 MiB image.

An ordinary GPT disk: protective MBR, sound primary header of 92 bytes at LBA 1 and entry array, sound backup at the end; both CRC-32s as the specification defines them (header CRC computed with its own field zero). What a careless reader does with it: computes a CRC-32 with the wrong seed or final XOR, or does not count the CRC field as zero: finds no table on a sound disk. Header CRC: CRC-32 with seed all ones and final XOR all ones over HeaderSize (92) bytes with the CRC field zeroed (efi.c:371).

The right list was read from this disk by Linux and by libblkid, libfdisk, gptfdisk, parted, grub, 7zip, sleuthkit, disktype.
