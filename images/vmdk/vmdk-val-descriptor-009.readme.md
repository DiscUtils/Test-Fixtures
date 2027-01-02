# vmdk-val-descriptor-009

**Facts:** files `disk.vmdk` (image, 196608 bytes). It is a disk of 64 MiB with 512-byte sectors: the disk's own content at 0+65536; the disk's own content at 1048576+65536; zeros elsewhere.

VMDK-VAL-DESCRIPTOR-009: the database is introduced by # The disk Data Base with a small d and a trailing space. finds the sections by the exact text of a comment, so it refuses the disk or loses the database.

Confirmed by qemu-img, qemu-io, libvmdk, 7zip. qemu is the writer too. No VMware program has read it.
