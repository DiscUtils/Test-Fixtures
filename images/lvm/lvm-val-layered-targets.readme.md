# lvm-val-layered-targets

**Facts** (generated from the build log and the tally): a 100 MiB image.

Volumes whose newest bytes are not where the segment list points: a cachevol in writeback mode, a writecache with uncommitted writeback, thin snapshots of an external origin, and an old snapshot with several exception areas. Mirrors and integrity images show the hidden layers a reader must skip. A reader that stops at the origin volume returns old data here.
