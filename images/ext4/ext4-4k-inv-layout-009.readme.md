# ext4-4k-inv-layout-009

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4; features none; no journal.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXT4-INV-LAYOUT-009: s_inodes_count set from 4096 to 4104 (parent dump), one group of 4096 inodes. The mistake it shows: A strict reader that does not test the inode count against the groups opens the volume without a word of the fault. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of EXT4-INV-LAYOUT-009: s_inodes_count set from 4096 to 4104 (parent dump), one group of 4096 inodes.
