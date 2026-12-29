# partitions-apm-inv-apm-001-b0

**Facts** (generated from the build log and the tally): a 64 MiB image.

This does not hold here: every map entry numbered 1 to pmMapBlkCnt of the first entry begins with the signature 'PM' (0x504D). What a careless reader does with it: a reader that stops at the bad entry returns only 1: LBA 1, 63 as if complete; one that skips it and renumbers returns data2 (LBA 16448, 8192) as number 2 and the free entry as 3; one that keeps the numbers but drops entry 2 hides the damage.

Linux: shows /1 alone. Linux ends the map at the first entry without a signature and says nothing. Partly confirmed: libblkid, 7zip and sleuthkit refuse the table, which is the strict answer; no program that was run gives the lenient list.
