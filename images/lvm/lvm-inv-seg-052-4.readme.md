# lvm-inv-seg-052-4

**Facts** (generated from the build log and the tally): a 128 MiB image.

Takes a cache without a metadata_format for one of format 1, whose dirty flags stand in the mapping: every cached block counts as clean, and older bytes of the origin come out. The driver does not start the volume.
