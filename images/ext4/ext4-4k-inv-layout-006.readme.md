# ext4-4k-inv-layout-006

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4; features none; no journal.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXT4-INV-LAYOUT-006: s_desc_size set to 129 on a 64bit volume (descriptor size 64). The mistake it shows: A strict reader that does not test the descriptor size opens the volume without a word of the fault: the one descriptor starts at the same byte. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of EXT4-INV-LAYOUT-006: s_desc_size set to 129 on a 64bit volume (descriptor size 64).
