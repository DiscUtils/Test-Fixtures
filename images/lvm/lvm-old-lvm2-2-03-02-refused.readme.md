# lvm-old-lvm2-2-03-02-refused

**Facts** (generated from the build log and the tally): a 4 GiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. LVM-VDO-275: lvm:seg.type=vdo-pool & lvm:seg.block_map_period. The mistake it shows: Shows the group without the pool, or the volume with other data, for the three keys that are missing. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

VDO pools with the keys of lvm2 2.03.02, some of which were renamed or dropped later. Today's lvm2 refuses the groups.
