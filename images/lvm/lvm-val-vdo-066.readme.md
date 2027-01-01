# lvm-val-vdo-066

**Facts** (generated from the build log and the tally): a 4 GiB image.

The first 4 MiB were overwritten, and only the recovery journal knows the newer blocks. Replays a journal of another recovery than the super block says. The driver finds no entry, and all of these blocks are older.
