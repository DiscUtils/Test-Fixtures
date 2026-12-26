# ext4-4k-inv-layout-003

**Facts** (generated from the build log and the tally): a 32 MiB image; ext4; features none; no journal.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXT4-INV-LAYOUT-003: s_clusters_per_group set from 256 to 128 (parent dump) while s_blocks_per_group stays 4096 (16 blocks per cluster). That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of EXT4-INV-LAYOUT-003: s_clusters_per_group set from 256 to 128 (parent dump) while s_blocks_per_group stays 4096 (16 blocks per cluster).
