# lvm-inv-label-001

**Facts** (generated from the build log and the tally): a 100 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. LVM-INV-LABEL-001: label_header of PV P: sector_xl = le64:4. The mistake it shows: Looks for a label past the first four sectors: the volume is read. The driver sees no PV.

Looks for a label past the first four sectors: the volume is read. The driver sees no PV.
