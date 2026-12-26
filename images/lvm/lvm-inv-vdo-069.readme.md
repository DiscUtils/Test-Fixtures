# lvm-inv-vdo-069

**Facts** (generated from the build log and the tally): a 4 GiB image.

The first 4 MiB were overwritten, and only the recovery journal knows the newer blocks. Replays a journal whose blocks are of two formats. The driver replays nothing and goes read-only: all of these blocks are older.
