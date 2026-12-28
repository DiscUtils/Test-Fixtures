# exfat-inv-boot-009-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXFAT-INV-BOOT-009. The mistake it shows: Computes a sector from cluster 1 without a check, reads the root from outside the cluster heap and lists /a.bin and /b.bin under the label OUTSIDE instead of refusing. Right: refused; a boot-sector field with a forbidden value (rules.md section 7), in both regions, so neither copy serves. Linux refuses while it counts the root chain. fsck.exfat passes both boot sectors and stops at the root check with exit 4. Seen (linux 7.3, fsck.exfat 1.4.5): the mount fails with 'invalid access to FAT (entry 0x00000001)', fsck.exfat exits 4; the same bytes placed as the root in a free cluster list /a.bin and /b.bin whole under the label OUTSIDE.

This does not hold here: FirstClusterOfRootDirectory is at least 2 and at most ClusterCount + 1. What a careless reader does with it: computes a sector from cluster 1 without a check, reads the root from outside the cluster heap and lists /a.bin and /b.bin under the label OUTSIDE instead of refusing.
