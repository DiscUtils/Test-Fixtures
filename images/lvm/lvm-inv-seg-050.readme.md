# lvm-inv-seg-050

**Facts** (generated from the build log and the tally): a 64 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. LVM-INV-SEG-050: lvm2_text_metadata of VG vg: logical_volumes/thin1/segment_count = segment_count = 1 -> segment_count = 2; lvm2_text_metadata of VG vg: logical_volumes/thin1/segment1/extent_count = extent_count = 4 -> extent_count = 2; lvm2_text_metadata of VG vg: logical_volumes/thin1/segment1/device_id = device_id = 1 -> device_id = 1 } segment2 { start_extent = 2 extent_count = 2 type = "zero". The mistake it shows: Falls back to the older text, in the second area, because a thin volume has a second segment: there the volumes a and b have each other's extents. The newest text can be read, so it counts, and the driver refuses the whole group. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Takes the newest text, in the first area, although a thin volume has a second segment: there the volumes a and b have each other's extents. The driver takes this text, too, and refuses the whole group.
