# fat-16-bpb-of-dos-331

**Facts** (generated from the build log and the tally): a 40 MiB image.

A boot sector as DOS 3.31 wrote it: its fields end at byte 36, boot code follows. What a careless reader does with it: takes the volume only with the extended boot signature 0x29.
