# vmdk-val-high-grain

**Facts:** files `disk.vmdk` (image, 4295098368 bytes). It is a disk of 64 MiB with 512-byte sectors: the disk's own content at 0+196608; zeros elsewhere.

VMDK-VAL-GRAIN-007: A grain at sector 8388608 or above of the extent file. A reader that computes the byte offset in 32 bits returns the data at a wrapped position.

Confirmed by qemu-img, qemu-io, libvmdk, 7zip. qemu is the writer too. No VMware program has read it.
