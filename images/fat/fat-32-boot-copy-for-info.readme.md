# fat-32-boot-copy-for-info

**Facts** (generated from the build log and the tally): a 40 MiB image.

Two reserved sectors: the second is the backup boot sector and named as FSInfo too. What a careless reader does with it: refuses a volume whose FSInfo signatures are wrong.
