# lvm-inv-vdo-072

**Facts** (generated from the build log and the tally): a 4 GiB image.

The first 4 MiB were overwritten, and only the recovery journal knows the newer blocks. Replays a journal with an entry for the block map's tree that names block 0. The driver replays nothing and goes read-only: all of these blocks are older.
