# lvm-inv-seg-058

**Facts** (generated from the build log and the tally): a 64 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. LVM-INV-SEG-058: lvm2_text_metadata of VG vg, newest text (seqno 17) in pv0.mda1: logical_volumes/thin1/segment1/thin_pool = "pool" -> "ext". The mistake it shows: Falls back to the older text, in the second area, because a thin volume's pool is a plain volume: there the volumes a and b have each other's extents. The newest text can be read, so it counts, and the driver refuses the whole group. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Takes the newest text, in the first area, although a thin volume's pool is a plain volume: there the volumes a and b have each other's extents. The driver takes this text, too, and refuses the whole group.
