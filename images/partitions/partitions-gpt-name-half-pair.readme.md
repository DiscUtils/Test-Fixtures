# partitions-gpt-name-half-pair

**Facts** (generated from the build log and the tally): a 64 MiB image.

A name holding an unpaired surrogate (not valid UTF-16), e.g. a lead surrogate in the 36th unit. What a careless reader does with it: decodes names with a strict UTF-16 decoder that throws, so the whole table or listing fails on this image instead of returning both partitions. Linux does not validate: D800 & 0x7f is zero, so PARTNAME is the 35 characters. freebsd gives U+FFFD, gptfdisk cuts the name before the unit (traces/other-readers-2.md).

The right list was read from this disk by Linux and by libblkid, libfdisk, gptfdisk, parted, grub, 7zip, sleuthkit, disktype.
