# lvm-inv-vdo-071-1

**Facts** (generated from the build log and the tally): a 4 GiB image.

The first 4 MiB were overwritten, and only the recovery journal knows the newer blocks. Replays a journal with an entry for a page past the end of the volume. The driver replays nothing and goes read-only: all of these blocks are older.
