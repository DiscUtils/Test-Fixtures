# reiser3-val-35-old-layout

**Facts** (generated from the build log and the tally): an image.

The layout of before 3.5.12: the superblock at byte 8192 and the log behind it. A reader that probes only byte 65536 finds no superblock on a volume of the old layout, which has it at byte 8192; its user sees no file system.
