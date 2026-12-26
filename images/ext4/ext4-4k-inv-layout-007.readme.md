# ext4-4k-inv-layout-007

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4; features none; no journal.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXT4-INV-LAYOUT-007: s_inodes_per_group set to 0. The mistake it shows: A reader that does not test the value divides by zero, or finds no inode, instead of refusing the superblock. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of EXT4-INV-LAYOUT-007: s_inodes_per_group set to 0.
