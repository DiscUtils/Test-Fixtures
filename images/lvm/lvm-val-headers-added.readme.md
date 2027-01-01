# lvm-val-headers-added

**Facts** (generated from the build log and the tally): a 100 MiB image.

Disks and groups that lvm2 still reads although something around the text has changed: a header with an older size, a repaired header, two groups with one id, a clone beside its original. A reader that keys groups or volumes by id alone mixes up the last two.
