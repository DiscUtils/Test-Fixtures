# exfat-inv-fat-001-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: The upper three bytes of FatEntry[0] are FFh and FatEntry[1] is FFFFFFFFh. What a careless reader does with it: validates the two entries before mounting and refuses a volume whose files the reference lists and reads.
