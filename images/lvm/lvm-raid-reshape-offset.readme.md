# lvm-raid-reshape-offset

**Facts** (generated from the build log and the tally): a 100 MiB image.

A raid5 that gains a stripe, set back to lvm2's commit where the text already names a data offset and the superblocks still show the old array. A reader that takes the offset from the superblocks reads every image too early.
