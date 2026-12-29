# partitions-gpt-entry-residue

**Facts** (generated from the build log and the tally): a 64 MiB image.

An entry whose type GUID is all zero while StartingLBA, EndingLBA, unique GUID and name still hold old values (a deleted entry with residue). What a careless reader does with it: decides "used" by a non-zero LBA or by the whole entry being zero and lists partition 2 (40960, 8192 sectors, 0x22), which does not exist. A zero PartitionTypeGUID marks the entry unused (uefi-spec:uefi-2.11.txt:12769-12771, Table 5.7 'Unused Entry'). The sentence 'If all the fields ... are zero, the entry is not in use' (uefi-spec:uefi-2.11.txt:12585) does not make a residue entry used.

The right list was read from this disk by Linux and by libblkid, parted, grub, 7zip, disktype.
