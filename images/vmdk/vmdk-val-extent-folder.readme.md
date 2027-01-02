# vmdk-val-extent-folder

**Facts:** files `disk.vmdk` (image, 349 bytes), `data/disk-flat.vmdk` (extent, 67108864 bytes), `disk-flat.vmdk` (decoy, 67108864 bytes). It is a disk of 64 MiB with 512-byte sectors: the disk's own content at 1048576+65536; zeros elsewhere.

VMDK-VAL-EXTENT-007: extent file name with a folder part, relative to the descriptor. keeps only the last part of the name, or starts from the current folder, and opens a wrong file or none.

Confirmed by qemu-img, qemu-io, 7zip. qemu is the writer too. libvmdk: refuses (vmdkmount reads no monolithicFlat disk, sound or not). No VMware program has read it.
