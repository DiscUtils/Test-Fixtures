# ext4-4k-inv-layout-008

**Facts** (generated from the build log and the tally): a 80000 KiB image; ext4; features none; no journal.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXT4-INV-LAYOUT-008: on a one-group volume of 20000 blocks: s_inodes_per_group set to 4095 (not a multiple of 8); s_inodes_count stays 4096. The mistake it shows: A reader that does not test the alignment mounts the volume and lists and reads the subject file; the driver refuses the mount. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

s_inodes_per_group alone is 4095, not a multiple of 8, while s_inodes_count stays 4096. The driver refuses the mount for the value; e2fsck corrects the inode count to 4095 and keeps the inodes per group, so the repaired volume is still refused.
