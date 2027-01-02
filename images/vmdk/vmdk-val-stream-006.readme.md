# vmdk-val-stream-006

**Facts:** files `disk.vmdk` (image, 73216 bytes). It is a disk of 64 MiB with 512-byte sectors: the disk's own content at 0+65536; the disk's own content at 33554432+65536; zeros elsewhere.

VMDK-VAL-STREAM-006: One marker sector stands before each grain table and before the directory; GD entries and gdOffset name the sector behind it. A reader that takes the named sector for the marker and skips one, or reads the marker as entries, maps the wrong grains.

Confirmed by qemu-img, qemu-io, libvmdk, 7zip. qemu is the writer too. No VMware program has read it.
