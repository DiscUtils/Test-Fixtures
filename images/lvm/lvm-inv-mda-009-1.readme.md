# lvm-inv-mda-009-1

**Facts** (generated from the build log and the tally): a 64 MiB image.

Two PVs with one metadata area each; the header checksum of the first PV's area is wrong. The driver keeps that PV and reads both volumes from the text on the other one. A reader that gives the whole PV up over the bad header loses lv0, which lies on it.
