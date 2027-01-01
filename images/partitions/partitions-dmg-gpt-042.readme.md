# partitions-dmg-gpt-042

**Facts** (generated from the build log and the tally): a 64 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. PARTITIONS-DMG-GPT-042: --size 67108864. The mistake it shows: Silently returns only partition 1, dropping the second (or cuts it to end at LBA 131071). That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

A disk of 96 MiB was copied to one of 64 MiB: the primary GPT is whole and its CRCs are right, its entry 2 ends at LBA 163839, past the last LBA 131071, and the backup array and header are gone. What a careless reader does with it: silently returns only partition 1, dropping the second (or cuts it to end at LBA 131071).

Both partitions, as the primary table has them, were read from this disk by gptfdisk, grub, 7zip, sleuthkit, disktype. Linux, libblkid and parted find no table on it, since LastUsableLBA lies past the disk, and that is right too; libfdisk falls back to the 0xEE entry of the MBR.
