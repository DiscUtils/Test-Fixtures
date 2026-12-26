# fat-32-info-copy-same

**Facts** (generated from the build log and the tally): a 40 MiB image.

The copy of FSInfo behind the backup boot sector is byte for byte the FSInfo in use: it was copied after the last unmount, for Linux keeps only the first up to date. What a careless reader does with it: no reader needs the copy: one that refuses the volume because a second FSInfo is there shows nothing of it. Both hold the same numbers, so one that takes them from the copy is right here.
