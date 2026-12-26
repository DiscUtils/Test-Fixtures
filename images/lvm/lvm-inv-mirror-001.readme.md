# lvm-inv-mirror-001

**Facts** (generated from the build log and the tally): a 64 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. LVM-INV-MIRROR-001: lvm2_text_metadata current text of VG vg, segment1 of lv0: logical_volumes/lv0/segment1/region_size = region_size = 1024 -> region_size = 32768. The mistake it shows: Falls back to the older text, in the second area, because a mirror's region is larger than the mirror: there the volumes a and b have each other's extents. The newest text can be read, so it counts, and the driver refuses the whole group. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Takes the newest text, in the first area, although a mirror's region is larger than the mirror: there the volumes a and b have each other's extents. The driver takes this text, too, and refuses the whole group.
