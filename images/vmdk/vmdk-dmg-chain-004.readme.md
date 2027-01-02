# vmdk-dmg-chain-004

**Facts:** files `disk.vmdk` (image, 512 bytes), `disk-flat.vmdk` (extent, 67108864 bytes). It is a disk of 64 MiB with 512-byte sectors: the disk's own content at 0+65536; zeros elsewhere.

VMDK-DMG-CHAIN-004: After qemu's first write a separate descriptor file ends in NUL bytes behind its last line end. A reader that refuses NUL in a descriptor file, or takes the NUL bytes as one more line, refuses a disk that is whole.

Confirmed by qemu-img, qemu-io, 7zip. qemu is the writer too. libvmdk: refuses (vmdkmount reads no monolithicFlat disk, sound or not). No VMware program has read it.
