# ext4-4k-inv-layout-014

**Facts** (generated from the build log and the tally): a 4 MiB image; ext4; features none; no journal.

Break of EXT4-INV-LAYOUT-014: s_first_meta_bg set from 1 to 4 (the volume has 33 groups, 64-byte descriptors, 1 KiB blocks, so 3 descriptor blocks).
