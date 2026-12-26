# fat-12-root-17

**Facts** (generated from the build log and the tally): a 1440 KiB image.

A root of 17 entries, as mkfs.fat -r makes it: they end inside a sector, and Linux refuses the volume. What a careless reader does with it: rounds the root's sectors up.
