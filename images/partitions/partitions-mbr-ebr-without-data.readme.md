# partitions-mbr-ebr-without-data

**Facts** (generated from the build log and the tally): a 64 MiB image.

An EBR whose data entry is empty while its link entry is used (a first EBR with only a link in entry 2; the EBR at the extended start stays). What a careless reader does with it: ends the chain at the empty data entry, returning no logical partitions, or counts the empty EBR as a number so the first logical is 6 instead of 5. Following the link with 5 is agreed (libfdisk, parted, grub, Apple; Linux and libblkid too); edk2 and freebsd stop with no logicals, gptfdisk gives the empty entry number 5; the defining source is silent.

The right list was read from this disk by Linux and by libblkid, libfdisk, parted, grub, 7zip, sleuthkit, disktype.
