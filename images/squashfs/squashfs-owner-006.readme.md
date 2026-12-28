# squashfs-owner-006

**Facts** (generated from the build log and the tally): an image; SquashFS 4.0, gzip, 131072-byte blocks, 65537 inodes, 10 fragment blocks.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. SQUASHFS-OWNER-006: squashfs:sb.no_ids=0. The mistake it shows: 65536 ids, whose count is 0 in the superblock: opens the volume without its files, or with an owner of 0. One that takes 0 for 65536 gives the true files; its 65537 lines are too many for a manifest, so there is no lenient answer for it.

SQUASHFS-OWNER-006: id table with 65536 distinct ids (the writers' limit; index 65535 used; the superblock's 16-bit no_ids reads 0).
65536 ids, whose count is 0 in the superblock: a right reader refuses the volume. One that takes 0 for 65536 would give the true files; the manifest has no lenient answer for it, since that listing has 65537 lines.
