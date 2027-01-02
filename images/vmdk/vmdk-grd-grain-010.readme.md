# vmdk-grd-grain-010

**Facts:** files `disk.vmdk` (image, 196608 bytes). It is a disk of 64 MiB with 512-byte sectors: the disk's own content at 0+65536; an error for every sector of 33554432+33554432; zeros elsewhere.

VMDK-GRD-GRAIN-010: One directory entry that points past the end of a file whose other tables and grains are sound. A reader reads the table outside the file and crashes, or takes the failed read as absent and returns zeros for 32 MiB.

**Two answers are right:** the listing, or: a reader may instead use the intact redundant table, which gives the content that was written at 32 MiB.

Confirmed by libvmdk. qemu-img: not-detected (differs: 33554432+33554432 no error but zeros). qemu-io: not-detected (differs: 33554432+33554432 no error but zeros). 7zip: refuses (ERROR: disk.vmdk disk.vmdk Open ERROR: Cannot open the file as [VMDK] archive). No VMware program has read it.
