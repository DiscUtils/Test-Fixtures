# lvm-inv-pv-011

**Facts** (generated from the build log and the tally): a 64 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. LVM-INV-PV-011: lvm2_text_metadata of VG vg, newest text (seqno 6, on the first PV): every "m_mimage_1" = "pv0", that is the section name logical_volumes/m_mimage_1 and the second name in logical_volumes/m/segment1/mirrors. The mistake it shows: Silently uses the older text (seqno 5) of the other PV, as the mirror of the newest one names the area pv0 twice over: there the volumes a and b have each other's extents. The newest text is valid by its checksum and is the one that counts; the driver refuses the group. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Takes the newest text, in the first area, although a mirror's image has the name of a disk: there the volumes a and b have each other's extents. The driver takes this text, too, and refuses the whole group.
