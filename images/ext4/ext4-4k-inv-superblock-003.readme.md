# ext4-4k-inv-superblock-003

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4; features none; no journal.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXT4-INV-SUPERBLOCK-003: s_feature_incompat 0x000022c2 ORed with bit 31, to 0x800022c2. The mistake it shows: A strict reader that does not test for unknown incompatible features opens the volume without a word of the fault. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of EXT4-INV-SUPERBLOCK-003: s_feature_incompat 0x000022c2 ORed with bit 31, to 0x800022c2.
