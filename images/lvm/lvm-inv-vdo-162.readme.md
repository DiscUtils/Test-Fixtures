# lvm-inv-vdo-162

**Facts** (generated from the build log and the tally): a 4 GiB image.

The first 4 MiB were overwritten, and only the recovery journal knows the newer blocks. Takes the journal's size from the partition table, which says 3, and does not find them. The driver takes it from the configuration.
