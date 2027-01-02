# vmdk-val-absent-table

**Facts:** files `disk.vmdk` (image, 19456 bytes). It is a disk of 64 MiB with 512-byte sectors: the disk's own content at 0+65536; zeros elsewhere.

VMDK-VAL-GRAIN-005: A directory entry of 0: a whole grain table absent, in a stream with a region never written. A reader that follows sector 0 parses the header as a grain table and fails or returns garbage instead of zeros.

Confirmed by qemu-img, qemu-io, libvmdk. 7zip: refuses (7-Zip reads no stream without a marker before its tables, sound or not). No VMware program has read it.
