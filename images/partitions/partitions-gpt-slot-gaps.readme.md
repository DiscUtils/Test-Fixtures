# partitions-gpt-slot-gaps

**Facts** (generated from the build log and the tally): a 64 MiB image.

Unused entries (zero type GUID) between used ones (slot 1 empty, e.g. used slots 2, 5 and 128, or 1, 3 and 6 after deletions): an unused entry neither ends the array nor shifts the numbers. What a careless reader does with it: stops at the first unused entry (here slot 1, so it returns no partitions at all) or numbers the used entries 1, 2, 3 instead of 2, 5, 128. linux takes number = table place and skips unused entries (efi.c:727-741); traces/other-readers-2.md: every program read gives slot numbers.

The right list was read from this disk by Linux and by libblkid, libfdisk, gptfdisk, parted, grub, 7zip, sleuthkit, disktype.
