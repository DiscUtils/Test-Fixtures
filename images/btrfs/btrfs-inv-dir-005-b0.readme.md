# btrfs-inv-dir-005-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

This does not hold here: A directory entry name holds no "/" and no NUL byte and is neither "." nor "..". What a careless reader does with it: Returns the name `app/e`, which leads into another path. Right: the listing ends with an error at this entry.
