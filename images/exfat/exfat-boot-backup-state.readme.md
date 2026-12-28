# exfat-boot-backup-state

**Facts** (generated from the build log and the tally): a 16 MiB image.

The backup boot sector says dirty, failing and 90 percent in use. What a careless reader does with it: takes the state from the backup and reports a dirty or failing volume, or compares the two sectors and refuses. The specification (3.1) has a reader treat these two fields of the backup as stale. Linux reads sectors 0 to 11 only; fsck.exfat reads the backup only when the main region fails. A volume Linux has mounted differs the same way, as it updates sector 0 only. A damaged backup is EXFAT-INV-REGION-004.
