# exfat-inv-boot-007-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXFAT-INV-BOOT-007: main boot sector (sector 0 of the main boot region) FatLength@84 u32le 28 backup boot sector (sector 0 of the backup boot region) FatLength@84 u32le 28 --sums main --sums backup. The mistake it shows: Reads FAT entries of high clusters from beyond the FAT and returns wrong chains. Right: refused; a boot-sector field with a forbidden value (rules.md section 7), in both regions, so neither copy serves. Linux refuses. fsck.exfat does not test FatLength and follows the chains in use, which lie in the first sector, so it exits 0.

This does not hold here: FatLength is at least ceil((ClusterCount + 2) * 4 / 2^BytesPerSectorShift) sectors. What a careless reader does with it: reads FAT entries of high clusters from beyond the FAT and returns wrong chains.
