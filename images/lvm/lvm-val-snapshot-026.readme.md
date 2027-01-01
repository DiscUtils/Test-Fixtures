# lvm-val-snapshot-026

**Facts** (generated from the build log and the tally): a 64 MiB image.

One origin with two old snapshots taken before and after a write to its first 16 KiB, so that the two stores differ: a reader that keeps one snapshot per origin gives snap2 the bytes of snap1. It replaces lvm-val-snap-written's pair, whose snapshots were both taken before the write and held the same bytes.
