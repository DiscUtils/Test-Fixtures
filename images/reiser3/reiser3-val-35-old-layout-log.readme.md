# reiser3-val-35-old-layout-log

**Facts** (generated from the build log and the tally): an image.

The old layout with an older copy of the superblock in the log at byte 65536, where newer volumes have theirs. A reader that probes byte 65536 first and does not see that this block lies inside the log takes an old logged copy for the superblock of an old-layout volume; its user sees an old state or a broken tree.
