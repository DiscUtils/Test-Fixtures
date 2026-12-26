# lvm-inv-mda-009

**Facts** (generated from the build log and the tally): a 64 MiB image.

Takes the metadata header of the second area without its checksum: it names a text with the highest seqno, where lv0 and lv1 have each other's extents. The driver takes the text of the first area. The reader also leaves out the check of LVM-INV-MDA-003, which this break fails too.
