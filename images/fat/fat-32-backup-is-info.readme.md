# fat-32-backup-is-info

**Facts** (generated from the build log and the tally): a 40 MiB image.

The boot sector names one sector for its backup and for FSInfo. What a careless reader does with it: reads the fields of a FAT32 volume from the backup boot sector.
