# lvm-inv-vdo-009

**Facts** (generated from the build log and the tally): a 4 GiB image.

The first 4 MiB were overwritten, only the recovery journal knows the newer blocks, and the volume's state is one that nobody knows. Replays the journal. The driver replays only in the states it knows, and shows the older blocks.
