# ext4-4k-inv-superblock-005

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4; features none; no journal.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXT4-INV-SUPERBLOCK-005: s_inode_size set from 256 to 192 (not a power of two). The mistake it shows: A reader that takes the inode size at its word reads the root folder at a wrong byte and fails there instead of refusing the superblock. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of EXT4-INV-SUPERBLOCK-005: s_inode_size set from 256 to 192 (not a power of two).
