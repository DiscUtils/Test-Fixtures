# vmdk-val-stream-005

**Facts:** files `disk.vmdk` (image, 144896 bytes). It is a disk of 4 MiB with 512-byte sectors: 32 stretches of content; 32 stretches of given bytes.

VMDK-VAL-STREAM-005: The grains of a stream lie in the file in the order in which compression threads finished, not in LBA order. A reader that walks the stream by its markers and expects ascending LBAs refuses the disk or misplaces data.

VMDK-VAL-DESCRIPTOR-002: keys that 5.0 does not list: encoding in the header, ddb.toolsInstallType and ddb.longContentID in the database, as vmdk-convert writes them. refuses a key it does not know, so the user cannot open a sound disk.

VMDK-VAL-DESCRIPTOR-011: the extent line of an embedded descriptor names a file that is not the opened one (vmdk-convert always writes disk; a renamed file). opens the named file instead of the one it has open, and fails or shows another disk.

Confirmed by qemu-img, qemu-io, libvmdk. 7zip: refuses (7-Zip reads no stream without a marker before its tables, sound or not). No VMware program has read it.
