# vmdk-val-header-009

**Facts:** files `disk.vmdk` (image, 27648 bytes). It is a disk of 64 MiB with 512-byte sectors: the disk's own content at 0+65536; the disk's own content at 1048576+65536; zeros elsewhere.

VMDK-VAL-HEADER-009: Stream with gdOffset all ones in the first header and the real offset in the footer. A reader that uses the first value as a sector number fails to open a valid stream disk.

Confirmed by qemu-img, qemu-io, libvmdk, 7zip. No VMware program has read it.
