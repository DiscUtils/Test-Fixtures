# lvm-old-lvm2-2-03-02-refused

**Facts** (generated from the build log and the tally): a 4 GiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. LVM-VDO-275: lvm:seg.type=vdo-pool & lvm:seg.block_map_period. The mistake it shows: Shows the group without the pool, or the volume with other data, for the three keys that are missing. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one. LVM-VDO-276: lvm:seg.type=vdo-pool & lvm:seg.use_read_cache=1. The mistake it shows: Opens the disk but leaves out a group or its volume, or shows a volume with another size or with other data than zeros. The pool segment has the lvm2 2.03.02 form: it has no minimum_io_size, block_map_era_length and max_discard, which current lvm2 requires, and it has the read cache keys, which current lvm2 ignores. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

VDO pools with the keys of lvm2 2.03.02, some of which were renamed or dropped later. Today's lvm2 refuses the groups.
