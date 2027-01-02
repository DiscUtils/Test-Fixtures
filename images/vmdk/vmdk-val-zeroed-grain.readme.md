# vmdk-val-zeroed-grain

**Facts:** files `disk.vmdk` (image, 196608 bytes). It is a disk of 64 MiB with 512-byte sectors: the disk's own content at 65536+65536; zeros elsewhere.

VMDK-VAL-GRAIN-003: Version 2, flag bit 2, an entry of 1 in a base disk. A reader that takes 1 as a sector number returns the descriptor text at sector 1 instead of zeros.

Confirmed by qemu-img, qemu-io, 7zip. qemu is the writer too. libvmdk: error-on-access (differs: 0+131072 other data; 131072+66977792 other data). No VMware program has read it.
