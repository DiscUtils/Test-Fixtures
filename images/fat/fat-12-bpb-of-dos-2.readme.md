# fat-12-bpb-of-dos-2

**Facts** (generated from the build log and the tally): a 1440 KiB image.

A boot sector as DOS 2.0 wrote it: its fields end at byte 24, boot code follows. What a careless reader does with it: takes the 32-bit number of sectors before the 16-bit one.
