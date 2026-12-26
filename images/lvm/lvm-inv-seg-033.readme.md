# lvm-inv-seg-033

**Facts** (generated from the build log and the tally): a 64 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. LVM-INV-SEG-033: lvm2_text_metadata of VG vg: logical_volumes/r1_rimage_1/segment1/extent_count = extent_count = 4 -> extent_count = 3. The mistake it shows: Falls back to the older text, in the second area, because a raid's images differ in length: there the volumes a and b have each other's extents. The newest text can be read, so it counts, and the driver refuses the whole group. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Takes the newest text, in the first area, although a raid's images differ in length: there the volumes a and b have each other's extents. The driver takes this text, too, and refuses the whole group.
