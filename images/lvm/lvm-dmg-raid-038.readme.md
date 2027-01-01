# lvm-dmg-raid-038

**Facts** (generated from the build log and the tally): a 100 MiB image.

A mirror that went on in use after one of its two disks was lost: the second disk is blank, and the first one says so in the text and in its superblock. The first leg holds everything, also what was written after the loss, so the volume reads whole.
