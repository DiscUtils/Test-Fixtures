# partitions-val-gpt-022

**Facts** (generated from the build log and the tally): a 64 MiB image.

A name of all 36 UTF-16 units with no terminating zero, in an entry followed by a used one. What a careless reader does with it: looks for a terminating zero unit, so runs from entry 1 into entry 2 (which begins with the non-zero bytes of its type GUID) and returns a longer garbage name; or it reserves the 36th unit for the terminator and returns 35 characters. Linux converts exactly 36 units and returns all 36 characters.

The right list was read from this disk by Linux and by libblkid, libfdisk, gptfdisk, parted, grub, 7zip, sleuthkit, disktype.
