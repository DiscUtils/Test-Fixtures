# lvm-val-layouts-added

**Facts** (generated from the build log and the tally): a 100 MiB image.

Four forms that the larger images do not show. A mirror made without a first sync and never activated still has its log as lvcreate wrote it, all ones. Each image of a RAID1 lies on two disks and its metadata on a third. A move that was cut in pieces puts three segments under one volume, with older data in every place that must not be read. Three thin snapshots are recorded as removed: one had no origin, one a removed origin, one an origin that is still there.
