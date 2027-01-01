# btrfs-val-super-003

**Facts** (generated from the build log and the tally): a 1 GiB image.

Sectors of 64 KiB. The build host's kernel has pages of 4 KiB and refuses the volume, so there is no view of it; the arm64 kernel with pages of 64 KiB mounts it and returned the three files as written. What a careless reader does with it: Takes 4 KiB for the sector: refuses the volume, finds wrong checksums in `g`, a segment header in the wrong place in `f`, or cuts `m` at 4096 bytes. Right: every file.
