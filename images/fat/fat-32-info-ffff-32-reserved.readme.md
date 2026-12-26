# fat-32-info-ffff-32-reserved

**Facts** (generated from the build log and the tally): a 40 MiB image.

The boot sector says 0xFFFF for FSInfo, none; the disk has a sector of that number. What a careless reader does with it: refuses a volume whose FSInfo signatures are wrong.
