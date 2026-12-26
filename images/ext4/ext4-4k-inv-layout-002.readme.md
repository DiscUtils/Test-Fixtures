# ext4-4k-inv-layout-002

**Facts** (generated from the build log and the tally): a 80000 KiB image; ext4; features none; no journal.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXT4-INV-LAYOUT-002: on a one-group volume of 20000 blocks: s_clusters_per_group set to 32762 (not a multiple of 8); s_blocks_per_group stays 32768. The mistake it shows: A reader that does not test the alignment mounts the volume and lists and reads the subject file; the driver refuses the mount. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

s_clusters_per_group alone is 32762, not a multiple of 8, while s_blocks_per_group stays 32768. The driver refuses the mount for the alignment; e2fsck cannot open the volume, which has one group and so no backup superblock.
