# lvm-inv-thin-121

**Facts** (generated from the build log and the tally): a 64 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. LVM-INV-THIN-121: lvm2_text_metadata of VG vg, newest text (seqno 17) in pv0.mda1: logical_volumes/pool/segment1/type = "thin-pool" -> "zero". The text in the area of pv1 keeps seqno 16 and is not edited. The mistake it shows: Leaves out the check that the pool a thin volume names is a thin pool: returns thin1, snap and thin2 without an error, as zeros or as data. Or falls back to the older text (seqno 16) of the second area, although the newest text is whole and its checksum is right. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Takes the newest text, in the first area, although the pool that a thin volume names is a volume of zeros: there the volumes a and b have each other's extents. The driver takes this text, too, and refuses the whole group. The reader also leaves out the check of LVM-INV-SEG-058, which this break fails too.
