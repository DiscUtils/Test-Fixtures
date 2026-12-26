# ext4-1k-inv-layout-004

**Facts** (generated from the build log and the tally): a 40 MiB image; ext4; features none; no journal.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXT4-INV-LAYOUT-004: s_log_cluster_size set to 2 (4 KiB cluster) on a 1 KiB-block volume without bigalloc. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of EXT4-INV-LAYOUT-004: s_log_cluster_size set to 2 (4 KiB cluster) on a 1 KiB-block volume without bigalloc.
