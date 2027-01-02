# vmdk-chk-descriptor-005

**Facts:** files `disk.vmdk` (image, 512 bytes), `disk-flat.vmdk` (extent, 67108864 bytes). It is refused, or read as a disk of 64 MiB with 512-byte sectors: the disk's own content at 0+65536; the disk's own content at 1048576+65536; zeros elsewhere.

VMDK-CHK-DESCRIPTOR-005: createType with a value that nobody defines, over an ordinary extent line. falls back to a layout of its own in silence and shows wrong data, where it should refuse or go by the extent lines.

**Two answers are right:** to refuse the disk, or the listing: A reader may go by the extent line and return exactly the bytes of the flat extent (what was written at 0, what was written at 1 MiB, zeros elsewhere).

Confirmed by qemu-img, qemu-io. qemu is the writer too: only the writer itself read it back. libvmdk: refuses (vmdkmount reads no monolithicFlat disk, sound or not). 7zip: reads-as-valid (the lenient answer: every range as the listing says). No VMware program has read it.
