# vmdk-dmg-grain-011

**Facts:** files `disk.vmdk` (image, 12288 bytes). It is refused, or read as a disk of 64 MiB with 512-byte sectors: an error for every sector of 0+67108864.

VMDK-DMG-GRAIN-011: A copy that ends inside the directory or the tables, shorter than overHead. A reader that takes the missing tables as zero shows an empty disk instead of reporting the cut.

**Two answers are right:** to refuse the disk, or the listing: A reader may open the disk if every read that needs a missing table or grain gives an error, never zeros..

Confirmed by qemu-img, qemu-io, libvmdk, 7zip. qemu is the writer too. No VMware program has read it.
