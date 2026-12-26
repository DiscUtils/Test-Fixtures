# ext4-4k-inv-layout-004-bigalloc

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4; features none; no journal.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXT4-INV-LAYOUT-004: on a bigalloc volume: s_log_cluster_size 0 (1 KiB clusters) with 4 KiB blocks. The mistake it shows: A program that computes the cluster ratio as 1 << (log_cluster - log_block) shifts by a negative count or divides by 0. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

A bigalloc volume whose cluster size says 1 KiB with 4 KiB blocks. A program that computes the ratio without a check shifts by a negative count or divides by zero.
