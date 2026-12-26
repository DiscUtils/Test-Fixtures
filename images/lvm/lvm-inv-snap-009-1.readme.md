# lvm-inv-snap-009-1

**Facts** (generated from the build log and the tally): a 64 MiB image.

Tests the chunk size for 0 only and counts in chunks of 6 KiB: it meets no exception there, so the first 16 KiB of the snapshot come out as the origin's new bytes. The driver refuses the snapshot.
