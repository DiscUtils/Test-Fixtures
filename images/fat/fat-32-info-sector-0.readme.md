# fat-32-info-sector-0

**Facts** (generated from the build log and the tally): a 40 MiB image.

The boot sector names sector 0 for FSInfo, which lies in sector 1. What a careless reader does with it: 0 is no sector for it: a reader that reads the boot sector as FSInfo finds none.
