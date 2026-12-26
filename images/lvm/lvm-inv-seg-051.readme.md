# lvm-inv-seg-051

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. LVM-INV-SEG-051: lvm2_text_metadata of VG vg: logical_volumes/origin/segment1/cache_pool = cache_pool = "cp_cpool" -> cache_pool = "other". The mistake it shows: Falls back to the older text, in the second area, because a cache's pool is a plain volume: there the volumes a and b have each other's extents. The newest text can be read, so it counts, and the driver refuses the whole group. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Takes the newest text, in the first area, although a cache's pool is a plain volume: there the volumes a and b have each other's extents. The driver takes this text, too, and refuses the whole group.
