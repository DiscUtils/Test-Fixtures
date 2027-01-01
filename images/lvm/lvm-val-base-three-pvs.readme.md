# lvm-val-base-three-pvs

**Facts** (generated from the build log and the tally): a 100 MiB image.

The plain case a reader meets first: one volume group on three disks. The disks differ in their metadata areas (one, two and none), so a reader must take the layout from any disk that has it. It holds linear, striped, spanning, raid1, snapshot, thin and cached volumes, each filled with distinct data, and serves as the base for images made by editing fields.
