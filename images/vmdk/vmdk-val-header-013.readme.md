# vmdk-val-header-013

**Facts:** files `disk.vmdk` (image, 196608 bytes). It is a disk of 8 MiB with 512-byte sectors: the disk's own content at 0+65536; the disk's own content at 1048576+65536; zeros elsewhere.

VMDK-VAL-HEADER-013: grainSize a power of two other than 128 sectors, above 8: use 32, tables and grains laid out so. A reader with a fixed 64 KiB grain reads the wrong sectors.

Confirmed by qemu-img, qemu-io, libvmdk, 7zip. qemu is the writer too. No VMware program has read it.
