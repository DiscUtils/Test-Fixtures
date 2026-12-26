# ext4-4k-inv-layout-005

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4; features none; no journal.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXT4-INV-LAYOUT-005: s_log_block_size set to 7 (128 KiB) and s_log_cluster_size to 7 in one session. The mistake it shows: A reader that takes the block size at its word looks for the group descriptors at byte 131072, where none are, and fails there or lists nothing instead of refusing the superblock. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of EXT4-INV-LAYOUT-005: s_log_block_size set to 7 (128 KiB) and s_log_cluster_size to 7 in one session.
