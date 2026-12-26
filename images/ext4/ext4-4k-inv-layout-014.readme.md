# ext4-4k-inv-layout-014

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4; features none; no journal.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXT4-INV-LAYOUT-014: s_first_meta_bg set from 2 to 3 on a meta_bg volume of 32 groups with 64-byte descriptors and 1 KiB blocks, so 2 descriptor blocks, both in the classic place (MKE2FS_FIRST_META_BG=2). The mistake it shows: A reader that does not bound s_first_meta_bg by the number of descriptor blocks reads the same descriptors from the classic place and mounts; Linux refuses the mount. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of EXT4-INV-LAYOUT-014: s_first_meta_bg set from 2 to 3 on a meta_bg volume of 32 groups with 64-byte descriptors and 1 KiB blocks, so 2 descriptor blocks, both in the classic place (MKE2FS_FIRST_META_BG=2).
