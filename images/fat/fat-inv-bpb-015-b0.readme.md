# fat-inv-bpb-015-b0

**Facts** (generated from the build log and the tally): a 40 MiB image.

FSInfo is looked for in the first sector of the FAT. The mount trusts its free count. What a careless reader does with it: takes FSInfo without a look at its signatures.
