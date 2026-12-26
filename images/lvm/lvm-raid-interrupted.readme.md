# lvm-raid-interrupted

**Facts** (generated from the build log and the tally): a 200 MiB image.

A raid1 after `lvchange --resync` stopped halfway. The metadata volumes are visible and the volume is marked to be skipped, but the data is whole.
