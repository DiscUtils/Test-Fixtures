# btrfs-inv-dir-004-b0

**Facts** (generated from the build log and the tally): a 128 MiB image.

This does not hold here: The name of a directory entry is not empty (name_len >= 1). What a careless reader does with it: Lists an entry without a name, whose path is the folder itself, and walks it again without end. The item ends with its header, so nothing else is wrong in it. Right: the listing of d ends with an error.
