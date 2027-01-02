# vmdk-dmg-extent-012

**Facts:** files `disk.vmdk` (image, 512 bytes), `disk-flat.vmdk` (extent, 33554432 bytes). It is refused, or read as a disk of 64 MiB with 512-byte sectors: the disk's own content at 0+65536; an error for every sector of 33554432+33554432; zeros elsewhere.

VMDK-DMG-EXTENT-012: the FLAT file is shorter than its line and offset ask for. returns zeros or short data for the missing tail without an error.

**Two answers are right:** to refuse the disk, or the listing: A reader may open the disk and give an error for the range that fails (guest 32 MiB to 64 MiB), reading the rest as the listing says..

Confirmed by no outside reader. qemu-img: not-detected (differs: 33554432+33554432 no error but zeros). qemu-io: not-detected (differs: 33554432+33554432 no error but zeros). libvmdk: refuses (vmdkmount reads no monolithicFlat disk, sound or not). 7zip: error-on-access (differs: 33554432 bytes, not 67108864 [ERROR: Unavailable data : disk.img]). No VMware program has read it.
