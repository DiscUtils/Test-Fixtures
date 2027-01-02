# vmdk-val-flat-large

**Facts:** files `disk.vmdk` (image, 512 bytes), `disk-flat.vmdk` (extent, 1073775104 bytes). It is a disk of 1073775104 bytes with 512-byte sectors: the disk's own content at 0+65536; the disk's own content at 1073739776+4096; the disk's own content at 1073774592+512; zeros elsewhere.

VMDK-VAL-EXTENT-015: monolithicFlat disk with one FLAT extent of more than 2^21 sectors (1 GiB) and a sector count that is no multiple of 128. treats the flat extent as one grain, applies the grain size limit of sparse extents to it and refuses a sound disk.

Confirmed by qemu-img, qemu-io, 7zip. qemu is the writer too. libvmdk: refuses (vmdkmount reads no monolithicFlat disk, sound or not). No VMware program has read it.
