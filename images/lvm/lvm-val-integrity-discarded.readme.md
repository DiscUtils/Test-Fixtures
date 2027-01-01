# lvm-val-integrity-discarded

**Facts** (generated from the build log and the tally): a 200 MiB image.

Blocks that were discarded under dm-integrity and a raid1 with integrity on one image only. The discarded range has filler tags: the driver fails the read, and zeros are the wrong answer.
