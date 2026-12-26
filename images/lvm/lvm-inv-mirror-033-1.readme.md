# lvm-inv-mirror-033-1

**Facts** (generated from the build log and the tally): a 64 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. LVM-INV-MIRROR-033: lvm2_text_metadata current text of VG vg, segment1 of lv0: logical_volumes/lv0/segment1/mirrors[1] name = lv0_mimage_1 -> lv0_mimage_0. The mistake it shows: Falls back to the older text, in the second area, because a mirror has the same image twice: there the volumes a and b have each other's extents. The newest text can be read, so it counts, and the driver refuses the whole group. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Takes the newest text, in the first area, although a mirror has the same image twice: there the volumes a and b have each other's extents. The driver takes this text, too, and refuses the whole group.
