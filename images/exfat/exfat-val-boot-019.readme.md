# exfat-val-boot-019

**Facts** (generated from the build log and the tally): a 16 MiB image.

The volume is marked dirty. What a careless reader does with it: refuses a dirty volume and returns nothing, or reports it as clean. The spec lets only implementations that resolve inconsistencies clear the bit (3.1.13.2); fsck.exfat clears it after a completed run (without counting an error). Linux never clears a bit found set at mount. relan warns and mounts.
