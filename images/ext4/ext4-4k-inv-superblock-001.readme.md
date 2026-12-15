# ext4-4k-inv-superblock-001

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4; features none; no journal.

Break of EXT4-INV-SUPERBLOCK-001: the primary superblock's s_magic (volume byte 1080) zeroed on a volume without metadata_csum; the backups intact.
