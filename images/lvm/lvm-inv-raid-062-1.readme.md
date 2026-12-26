# lvm-inv-raid-062-1

**Facts** (generated from the build log and the tally): a 32 MiB image.

Reads a raid0 of which one disk has no label any more. The driver starts it all the same and fails the reads of the stripes on that disk.
