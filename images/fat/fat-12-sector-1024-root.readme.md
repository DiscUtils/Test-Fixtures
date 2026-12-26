# fat-12-sector-1024-root

**Facts** (generated from the build log and the tally): a 360 KiB image.

A floppy that mkfs.fat -S 1024 makes: the usual 112 entries of its root end inside a sector, and Linux refuses the volume. What a careless reader does with it: rounds the root's sectors up.
