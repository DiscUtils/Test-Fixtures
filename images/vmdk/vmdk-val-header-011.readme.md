# vmdk-val-header-011

**Facts:** files `disk.vmdk` (image, 196608 bytes). It is a disk of 1028 KiB with 512-byte sectors: the disk's own content at 0+65536; the disk's own content at 1048576+4096; zeros elsewhere.

VMDK-VAL-HEADER-011: Capacity ends inside a grain, which is allocated. A reader that rounds the capacity down to grains loses the tail of the disk, one that rounds up shows sectors past the end.

Confirmed by qemu-img, qemu-io, libvmdk, 7zip. qemu is the writer too. No VMware program has read it.
