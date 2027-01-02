# vmdk-val-extent-rdonly

**Facts:** files `disk.vmdk` (image, 387 bytes), `disk-flat.vmdk` (extent, 67108864 bytes), `second-flat.vmdk` (extent, 33554432 bytes). It is a disk of 96 MiB with 512-byte sectors: the disk's own content at 1048576+65536; the disk's own content at 68157440+65536; zeros elsewhere.

VMDK-VAL-EXTENT-005: an extent line with access RDONLY beside RW lines. knows only RW, drops the extent and shows a shorter or shifted disk.

Confirmed by libvmdk, 7zip. qemu-img: error-on-access (differs: 33554432 bytes, not 100663296; 1048576+65536 other data; 1114112+67043328 error: the data ends; 68157440+65536 error: the data ends). qemu-io: error-on-access (differs: 33554432 bytes, not 100663296; 1048576+65536 other data; 1114112+67043328 error: qemu-io: read failed: Input/output error; 68157440+65536 error: qemu-io: read failed: Input/output error [qemu-io: read failed: Input/output error]). No VMware program has read it.
