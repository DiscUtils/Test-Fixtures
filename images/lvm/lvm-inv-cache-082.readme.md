# lvm-inv-cache-082

**Facts** (generated from the build log and the tally): a 128 MiB image.

Works out the array block of a mapping from its number, though the first block is one entry short: every mapping behind it belongs to another cache block. The driver counts the entries one after another.
