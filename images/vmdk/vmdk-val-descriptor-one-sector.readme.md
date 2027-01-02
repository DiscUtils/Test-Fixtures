# vmdk-val-descriptor-one-sector

**Facts:** files `disk.vmdk` (image, 196608 bytes). It is a disk of 8 MiB with 512-byte sectors: the disk's own content at 0+65536; the disk's own content at 1048576+65536; zeros elsewhere.

VMDK-VAL-HEADER-016: descriptorSize 1 or 200 sectors. A reader that takes a fixed 20 sectors reads tables or markers as descriptor text, or cuts a long descriptor.

Confirmed by qemu-img, qemu-io, libvmdk, 7zip. qemu is the writer too. No VMware program has read it.
