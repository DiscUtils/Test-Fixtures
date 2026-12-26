# ext4-4k-inv-layout-033

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4; features none; no journal.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXT4-INV-LAYOUT-033: s_first_data_block 2049 on a volume of 2048 blocks of 4 KiB. The mistake it shows: A program that computes the group count as (blocks - first) / blocks_per_group underflows: an enormous count, a hang or a huge allocation. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of EXT4-INV-LAYOUT-033: s_first_data_block 2049 on a volume of 2048 blocks of 4 KiB. A program that computes the group count as (blocks - first) / blocks_per_group underflows: an enormous count, a hang or a huge allocation.
