# vmdk-val-descriptor-004

**Facts:** files `disk.vmdk` (image, 512 bytes), `disk-flat.vmdk` (extent, 67108864 bytes). It is a disk of 64 MiB with 512-byte sectors: the disk's own content at 0+65536; the disk's own content at 1048576+65536; zeros elsewhere.

VMDK-VAL-DESCRIPTOR-004: separate text descriptor and one FLAT extent file without a header. takes only the KDMV magic for VMDK, so it refuses the disk or shows the descriptor text as disk data.

Confirmed by qemu-img, qemu-io, 7zip. qemu is the writer too. libvmdk: refuses (vmdkmount reads no monolithicFlat disk, sound or not). No VMware program has read it.
