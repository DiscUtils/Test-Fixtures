# lvm-val-snap-written

**Facts** (generated from the build log and the tally): a 200 MiB image.

Old-style snapshots with a persistent exception store. The origin has changed since, so a snapshot read as if it were the origin returns the wrong data, and a chunk size or a merge that is ignored does too.
