# lvm-val-raid-written-1

**Facts** (generated from the build log and the tally): a 200 MiB image.

RAID volumes with the options that lvm2 offers beyond the plain levels: region and stripe sizes, sync rates, a write-mostly image, a level with a changed number of stripes. A reader that joins the images itself must take these values from the text and not from defaults.
