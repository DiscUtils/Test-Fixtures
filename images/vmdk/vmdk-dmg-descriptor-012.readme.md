# vmdk-dmg-descriptor-012

**Facts:** files `disk.vmdk` (image, 131072 bytes), `p.vmdk` (parent, 262144 bytes). It is refused, or read as a disk of 64 MiB with 512-byte sectors: the disk's own content at 65536+65536; an error for every sector of 0+65536; an error for every sector of 131072+66977792.

VMDK-DMG-DESCRIPTOR-012: monolithicSparse disk whose embedded descriptor sectors are zero; header, tables and grains are whole. goes by the header alone and says nothing of the lost type and parent, so a child's missing grains read as zeros.

**Two answers are right:** to refuse the disk, or the listing: A reader may open the child by its header and return its own grain (what was written at 64 KiB) if every read of an unallocated grain gives an error, never zeros.

Confirmed by qemu-img, qemu-io, libvmdk. qemu is the writer too. 7zip: not-detected (differs: 0+65536 no error but zeros; 131072+66977792 no error but zeros). No VMware program has read it.
