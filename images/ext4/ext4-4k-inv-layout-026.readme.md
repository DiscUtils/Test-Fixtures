# ext4-4k-inv-layout-026

**Facts** (generated from the build log and the tally): a 40 MiB image; ext4; features none; no journal.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXT4-INV-LAYOUT-026: s_log_groups_per_flex set from 4 to 32. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of EXT4-INV-LAYOUT-026: s_log_groups_per_flex set from 4 to 32.
