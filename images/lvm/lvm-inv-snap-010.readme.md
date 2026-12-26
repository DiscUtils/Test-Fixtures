# lvm-inv-snap-010

**Facts** (generated from the build log and the tally): a 64 MiB image.

Goes by chunks of 2 GiB and finds no exception: the first 16 KiB of the snapshot come out as the origin's new bytes. The driver refuses the snapshot.
