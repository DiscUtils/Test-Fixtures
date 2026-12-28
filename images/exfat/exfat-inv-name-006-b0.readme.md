# exfat-inv-name-006-b0

**Facts** (generated from the build log and the tally): a 16 MiB image.

This does not hold here: No File set records the name '.' or '..'. What a careless reader does with it: treats it as self or parent: a walk by path opens /d/.., gets the root, finds /d again and never ends, or extraction writes x.txt one level above its target.
