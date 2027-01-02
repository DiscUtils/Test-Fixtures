# vmdk-val-header-017

**Facts:** files `disk.vmdk` (image, 512 bytes), `disk-s001.vmdk` (extent, 196608 bytes). It is a disk of 64 MiB with 512-byte sectors: the disk's own content at 0+65536; the disk's own content at 1048576+65536; zeros elsewhere.

VMDK-VAL-HEADER-017: A -s001 extent whose header names descriptorOffset 1, size 20, those sectors zero. A reader that parses every embedded descriptor a header names refuses a valid split disk.

Confirmed by qemu-img, qemu-io, libvmdk, 7zip. qemu is the writer too. No VMware program has read it.
