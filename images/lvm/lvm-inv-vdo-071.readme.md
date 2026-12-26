# lvm-inv-vdo-071

**Facts** (generated from the build log and the tally): a 4 GiB image.

The first 4 MiB were overwritten, and only the recovery journal knows the newer blocks. Replays a journal with an entry for slot 812 of a page of 812. The driver replays nothing and goes read-only: all of these blocks are older.
