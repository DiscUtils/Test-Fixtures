# ext4-4k-inv-layout-013

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4; features none; no journal.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXT4-INV-LAYOUT-013: s_blocks_count_hi set to 32768 on the 64bit volume. The mistake it shows: A strict reader that does not test the block count opens the volume without a word of the fault, as one of 2^47 blocks. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of EXT4-INV-LAYOUT-013: s_blocks_count_hi set to 32768 on the 64bit volume.
