# lvm-val-thin-flagged

**Facts** (generated from the build log and the tally): a 100 MiB image.

Thin pools that a careful reader can still open although their superblock carries a flag. lvm2 has `thin_check` clear `needs_check` before it opens a pool, so the kernel never sees it; a reader that works on the image alone meets the flag as stored. The other pools show an empty, a partly filled and a full data space map.
