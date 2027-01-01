# lvm-val-vdo-high

**Facts** (generated from the build log and the tally): a 8 GiB image.

A VDO volume whose block numbers need more than 32 bits: they count from 2^32 blocks before its device, as an offset that `lvm_import_vdo` could leave. A reader that keeps only the low 32 bits of a block number, or that leaves the volume's offset out, reads the wrong blocks or none. Some of the data is compressed, so the high bits are needed there too.
