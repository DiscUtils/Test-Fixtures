# lvm-old-lvm2-2-02-05-refused

**Facts** (generated from the build log and the tally): a 33 GiB image.

An old release made a mirror log of one 8 KiB extent, too small for the bitmap of a mirror this size. The kernel refuses the volume. A reader that reads the first image on its own can still return the data.
