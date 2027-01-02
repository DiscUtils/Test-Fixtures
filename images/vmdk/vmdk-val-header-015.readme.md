# vmdk-val-header-015

**Facts:** files `disk.vmdk` (image, 196608 bytes). It is a disk of 64 MiB with 512-byte sectors: the disk's own content at 0+65536; the disk's own content at 1048576+65536; zeros elsewhere.

VMDK-VAL-HEADER-015: descriptorOffset a sector other than 1, the descriptor there. A reader that assumes byte 512 (qemu) finds no descriptor and loses CID, parent and createType, or refuses.

Confirmed by libvmdk, 7zip. qemu-img: refuses (qemu-img: Could not open 'disk.vmdk': Could not open 'disk.vmdk': Invalid argument). qemu-io: refuses (qemu-io: can't open device disk.vmdk: Could not open 'disk.vmdk': Invalid argument). No VMware program has read it.
