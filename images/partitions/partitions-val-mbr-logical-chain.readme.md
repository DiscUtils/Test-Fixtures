# partitions-val-mbr-logical-chain

**Facts** (generated from the build log and the tally): a 64 MiB image.

An extended partition of type 0x05 holding a chain of three logical partitions of different sizes, each EBR with the logical partition in entry 1 and the link in entry 2; the second entry of the last EBR is all zeros (also the only EBR of a single logical partition). What a careless reader does with it: does not follow the chain, or lists the container as a partition: returns one partition of type 0x05 and no partitions 5, 6, 7. EBRs at LBA 32768, 47104, 63488; links (from 32768) 14336 and 30720; data entries start 2048 from their own EBR; entry 2 of EBR 3 and entries 3, 4 of all EBRs are zero. Numbers 5 and up in chain order are agreed by programs; the defining source is silent.

The logical partition entry (entry 1 of each EBR) holds a start relative to that EBR, seen from the second EBR on. What a careless reader does with it: adds the start to the extended partition's start or takes it as absolute: partitions 6 and 7 (adds to the extended start: both at LBA 34816) or all logicals (absolute: LBA 2048) have a wrong start and wrong bytes.

The link entry of an EBR holds a start relative to the start of the whole (outer) extended partition, not to the EBR that holds it, in a chain of at least three logical partitions. What a careless reader does with it: adds the link to the current EBR position: EBR 2's link (30720) is read at LBA 77824 instead of 63488, inside partition 7's content with no 55 AA, so partition 7 is missing. The first link gives the same sector either way, which is why three logicals are needed. ms-disks does not say what the link is relative to; programs agree on the outer extended start.

The right list was read from this disk by Linux and by libblkid, libfdisk, parted, grub, 7zip, sleuthkit, disktype.
