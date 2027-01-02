# vmdk-dmg-grain-008

**Facts:** files `disk.vmdk` (image, 196608 bytes). It is a disk of 64 MiB with 512-byte sectors: the disk's own content at 0+131072; zeros elsewhere.

VMDK-DMG-GRAIN-008: A new grain's entry stands in GT, the same entry of RGT still 0; the grain is whole. A reader that reads through the redundant copy returns zeros for written data, one that demands equal copies refuses the whole disk.

Confirmed by qemu-img, qemu-io, libvmdk, 7zip. qemu is the writer too. No VMware program has read it.
