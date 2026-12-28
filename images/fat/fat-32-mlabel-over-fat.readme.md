# fat-32-mlabel-over-fat

**Facts** (generated from the build log and the tally): a 40 MiB image.

The first FAT begins with a copy of FSInfo and of the sectors behind it, which mlabel wrote one sector too far. What a careless reader does with it: reads the last FAT copy.
