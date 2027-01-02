# vmdk-dmg-chain-003

**Facts:** files `x.vmdk` (image, 131072 bytes), `p.vmdk` (parent, 196608 bytes). It is refused, or read as a disk of 64 MiB with 512-byte sectors: the disk's own content at 65536+65536; an error for every sector of 0+65536; an error for every sector of 131072+66977792.

VMDK-DMG-CHAIN-003: The parent was written after the child was made, so its CID is no longer the child's parentCID. A reader that does not compare the two returns a mix of new parent data and old child data without a word.

**Two answers are right:** to refuse the disk, or the listing: A reader may open the disk and give an error for the range that fails (reads of x for grains that x does not hold (offset 0)), reading the rest as the listing says..

Confirmed by libvmdk. qemu-img: error-on-access (the lenient answer: every range as the listing says [qemu-img: error while reading at byte 0: Invalid argument]). qemu-io: error-on-access (the lenient answer: every range as the listing says [qemu-io: read failed: Invalid argument]). 7zip: refuses (7-Zip reads no child disk, sound or not). No VMware program has read it.
