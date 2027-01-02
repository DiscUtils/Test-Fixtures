# vmdk-val-header-019

**Facts:** files `disk.vmdk` (image, 196608 bytes). It is a disk of 64 MiB with 512-byte sectors: the disk's own content at 0+65536; the disk's own content at 1048576+65536; zeros elsewhere.

VMDK-VAL-HEADER-019: uncleanShutdown 1 on an extent with consistent tables. A reader that refuses the marked state, or demands a repair, refuses a readable disk.

Confirmed by qemu-img, qemu-io, libvmdk, 7zip. qemu is the writer too. No VMware program has read it.
