# vmdk-val-split-flat

**Facts:** files `disk.vmdk` (image, 512 bytes), `disk-f001.vmdk` (extent, 2147483648 bytes), `disk-f002.vmdk` (extent, 1048576 bytes). It is a disk of 2049 MiB with 512-byte sectors: the disk's own content at 0+32768; the disk's own content at 2147450880+65536; zeros elsewhere.

VMDK-VAL-EXTENT-001: two or more FLAT extent files, each with offset 0, data across the boundary. does not subtract the sizes of the earlier extents (or stops at the first) and shows wrong data or a short disk.

Confirmed by qemu-img, qemu-io, libvmdk, 7zip. qemu is the writer too. No VMware program has read it.
