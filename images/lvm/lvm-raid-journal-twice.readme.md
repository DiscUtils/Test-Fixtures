# lvm-raid-journal-twice

**Facts** (generated from the build log and the tally): a 600 MiB image.

The write journal of a raid5, started twice before a power cut. Old blocks lie behind the end of the new log with a jump in their sequence numbers, and must not be replayed.
