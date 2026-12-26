# lvm-inv-pv-012

**Facts** (generated from the build log and the tally): a 64 MiB image.

The group vg names the disk of the group vh as its own, and lva lies on it. Does not ask which group the disk itself belongs to: lva has the data of vh's lvb. The driver lists vg and does not start lva.
