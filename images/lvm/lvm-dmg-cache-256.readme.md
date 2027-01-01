# lvm-dmg-cache-256

**Facts** (generated from the build log and the tally): a 100 MiB image.

A dm-cache volume in writeback mode whose cache device is lost. The cache held a newer version of the first 64 KiB than the origin, so a reader that skips the missing cache and returns the origin alone gives stale bytes there.
