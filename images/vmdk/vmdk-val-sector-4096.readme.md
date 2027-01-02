# vmdk-val-sector-4096

**Facts:** files `disk.vmdk` (image, 19968 bytes). It is a disk of 64 MiB: the disk's own content at 0+4096; the disk's own content at 1048576+65536; given bytes at 4096+8; zeros elsewhere.

VMDK-VAL-DESCRIPTOR-014: ddb.logicalSectorSize and ddb.physicalSectorSize = "4096" beside an extent line and a header capacity counted in 512-byte sectors. multiplies the sector counts by the logical sector size and shows a disk eight times too large.

Confirmed by qemu-img, qemu-io, libvmdk. 7zip: refuses (7-Zip reads no stream without a marker before its tables, sound or not). No VMware program has read it.
