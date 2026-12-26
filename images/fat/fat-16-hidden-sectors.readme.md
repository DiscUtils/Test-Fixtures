# fat-16-hidden-sectors

**Facts** (generated from the build log and the tally): a 16 MiB image.

A volume that says it begins at sector 2048 of its disk, and an odd drive number. What a careless reader does with it: adds the hidden sectors to every sector number; no reader needs the field: one that takes something from it, or refuses the volume for it, is wrong.
