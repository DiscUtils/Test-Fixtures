# lvm-inv-cache-051-1

**Facts** (generated from the build log and the tally): a 128 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. LVM-INV-CACHE-051: lvm2_text_metadata of VG vg: logical_volumes/origin/segment1/chunk_size = chunk_size = 128 -> chunk_size = 4194304. The mistake it shows: Falls back to the older text, in the second area, because a cache on a cache volume has a chunk_size of 32: there the volumes a and b have each other's extents. The newest text can be read, so it counts, and the driver refuses the whole group. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Takes the newest text, in the first area, although a cache on a cache volume has a chunk_size of 32: there the volumes a and b have each other's extents. The driver takes this text, too, and refuses the whole group.
