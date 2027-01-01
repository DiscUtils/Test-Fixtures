# fat-dmg-boot-058

**Facts** (generated from the build log and the tally): a 40 MiB image.

Sector 0 of a FAT32 volume is lost (all zero); the backup boot sector at sector 6 is whole. What a careless reader does with it: takes the zeroed sector 0 for a disk without a BPB and reads it with the BPB of the floppy whose size is the next below (dos1x-any-size: wrong or no files), where a strict reader refuses and a lenient one reads the backup boot sector at sector 6.
