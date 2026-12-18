# ext4-4k-inv-layout-003

**Facts** (generated from the build log and the tally): a 32 MiB image; ext4; features none; no journal.

Break of EXT4-INV-LAYOUT-003: s_clusters_per_group set from 256 to 128 (parent dump) while s_blocks_per_group stays 4096 (16 blocks per cluster).
