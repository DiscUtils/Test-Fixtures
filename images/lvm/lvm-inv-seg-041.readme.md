# lvm-inv-seg-041

**Facts** (generated from the build log and the tally): a 64 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. LVM-INV-SEG-041: lvm2_text_metadata of VG vg: logical_volumes/r0/segment1/stripe_size = stripe_size = 128 -> stripe_size = 128\n\t\t\t\tdata_offset = 8192. The mistake it shows: Falls back to the older text, in the second area, because a raid0 has a data_offset: there the volumes a and b have each other's extents. The newest text can be read, so it counts, and the driver refuses the whole group. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Takes the newest text, in the first area, although a raid0 has a data_offset: there the volumes a and b have each other's extents. The driver takes this text, too, and refuses the whole group.
