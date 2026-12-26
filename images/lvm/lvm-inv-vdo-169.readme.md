# lvm-inv-vdo-169

**Facts** (generated from the build log and the tally): a 4 GiB image.

The first 4 MiB were overwritten, and only the recovery journal knows the newer blocks. The sequence number of its last block has 49 bits. Takes the low 48 of them and replays the journal. The driver goes read-only: all of these blocks are older.
