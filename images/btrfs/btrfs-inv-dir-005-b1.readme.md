# btrfs-inv-dir-005-b1

**Facts** (generated from the build log and the tally): a 128 MiB image.

This does not hold here: A directory entry name holds no "/" and no NUL byte and is neither "." nor "..". What a careless reader does with it: Joins the stored name `.` to the path, comes to the folder itself again and lists it without end, or shows a file as the folder. Right: only e and d are of use in d.
