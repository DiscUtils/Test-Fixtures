# ext4-4k-inv-superblock-001-old-copies

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4; features none; no journal.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXT4-INV-SUPERBLOCK-001: on a volume of eight groups: the primary s_magic zeroed; the backup superblocks and descriptor copies are as old as the format, although files were made later in groups that were unused then. The mistake it shows: A program that falls back to a backup copy believes its INODE_UNINIT flags and bg_itable_unused and leaves out the files made later. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The primary magic number is zeroed, so the driver refuses the volume. The backup copies are as old as the format: a program that recovers through one and believes its flags leaves out files made later.
