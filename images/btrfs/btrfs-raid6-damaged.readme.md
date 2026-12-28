# btrfs-raid6-damaged

**Facts** (generated from the build log and the tally): a 256 MiB image.

RAID6 on four devices with bad sectors in two data columns of one full stripe. What a careless reader does with it: Rebuilds with P alone, which two bad columns of one row defeat. Right: `big` rebuilt with P and Q.
