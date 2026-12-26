# lvm-inv-snap-026

**Facts** (generated from the build log and the tally): a 64 MiB image.

A snapshot's origin is another snapshot's store. Reads the blocks that it has not saved from that snapshot's content. The driver reads them from the store itself.
