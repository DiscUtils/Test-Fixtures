# vmdk-dmg-chain-009

**Facts:** files `x.vmdk` (image, 131072 bytes). It is refused, or read as a disk of 64 MiB with 512-byte sectors: the disk's own content at 65536+65536; an error for every sector of 0+65536; an error for every sector of 131072+66977792.

Left out: `p.vmdk` (parent).

VMDK-DMG-CHAIN-009: The file that the hint names is absent. A reader that opens the child all the same returns zeros for grains that only the parent holds.

**Two answers are right:** to refuse the disk, or the listing: A reader may open the disk and give an error for the range that fails (reads of grains that x does not hold (offset 0)), reading the rest as the listing says..

Confirmed by qemu-img, qemu-io, libvmdk. qemu is the writer too. 7zip: refuses (7-Zip reads no child disk, sound or not). No VMware program has read it.
