# vmdk-val-descriptor-007

**Facts:** files `disk.vmdk` (image, 196608 bytes). It is a disk of 64 MiB with 512-byte sectors: the disk's own content at 0+65536; the disk's own content at 1048576+65536; zeros elsewhere.

VMDK-VAL-DESCRIPTOR-007: descriptor with a disk database but without the three geometry keys. needs the geometry keys and refuses a readable disk or crashes.

Confirmed by qemu-img, qemu-io, libvmdk, 7zip. qemu is the writer too. No VMware program has read it.
