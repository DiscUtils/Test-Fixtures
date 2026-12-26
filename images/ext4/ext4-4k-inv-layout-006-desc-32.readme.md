# ext4-4k-inv-layout-006-desc-32

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4; features none; no journal.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXT4-INV-LAYOUT-006: s_desc_size set from 64 to 32 on a 64bit volume of several groups with files in groups above 0. The mistake it shows: A program that accepts 32 as a power of two reads the 64-byte table at a 32-byte stride: group 1 comes from the zero high halves of group 0 and its files are lost. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of EXT4-INV-LAYOUT-006: s_desc_size 32 on a 64bit volume, a power of two below the minimum of 64. A program that accepts it reads the descriptor table at the wrong stride; the driver refuses the mount.
