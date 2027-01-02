# reiser3-dmg-super-018

**Facts** (generated from the build log and the tally): a 64 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. REISER3-DMG-SUPER-018: super s_free_blocks count+0 ; super s_root_block 0 ; super s_fs_state 2 ; super s_tree_height 65535. The mistake it shows: A reader that takes the root block of a volume whose reiserfsck --rebuild-tree was broken off as a real block number reads block 0 as a tree node; its user sees garbage or a crash instead of a refusal.

The superblock names root block 0 and tree height 65535 and is marked fatally damaged; the old tree still stands behind it. A reader that takes the root block of a volume whose reiserfsck --rebuild-tree was broken off as a real block number reads block 0 as a tree node; its user sees garbage or a crash instead of a refusal.
