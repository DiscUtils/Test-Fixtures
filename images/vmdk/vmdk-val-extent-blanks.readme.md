# vmdk-val-extent-blanks

**Facts:** files `my disk.vmdk` (image, 512 bytes), `my disk-flat.vmdk` (extent, 67108864 bytes). It is a disk of 64 MiB with 512-byte sectors: the disk's own content at 1048576+65536; zeros elsewhere.

VMDK-VAL-EXTENT-006: extent file name with blanks inside the quotes. splits the line at blanks and opens a wrong file or none.

Confirmed by qemu-img, qemu-io, 7zip. qemu is the writer too. libvmdk: refuses (vmdkmount reads no monolithicFlat disk, sound or not). No VMware program has read it.
