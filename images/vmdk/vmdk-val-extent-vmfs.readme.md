# vmdk-val-extent-vmfs

**Facts:** files `disk.vmdk` (image, 332 bytes), `disk-flat.vmdk` (extent, 67108864 bytes). It is a disk of 64 MiB with 512-byte sectors: the disk's own content at 1048576+65536; zeros elsewhere.

VMDK-VAL-EXTENT-009: createType vmfs with a VMFS line that has no offset. knows only FLAT and SPARSE, or requires an offset, and refuses the disk or drops the extent.

Confirmed by qemu-img, qemu-io, libvmdk, 7zip. qemu is the writer too. No VMware program has read it.
