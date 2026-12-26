# ext4-4k-inv-superblock-001

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4; features none; no journal.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXT4-INV-SUPERBLOCK-001: the primary superblock's s_magic (volume byte 1080) zeroed on a volume without metadata_csum; the backups intact. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of EXT4-INV-SUPERBLOCK-001: the primary superblock's s_magic (volume byte 1080) zeroed on a volume without metadata_csum; the backups intact.
