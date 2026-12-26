# lvm-inv-vdo-022-3

**Facts** (generated from the build log and the tally): a 4 GiB image.

The first 4 MiB were overwritten, and only the recovery journal knows the newer blocks. Takes in a journal block whose sectors have another check byte. The driver takes it for the end of the journal, and the blocks from there on are older.
