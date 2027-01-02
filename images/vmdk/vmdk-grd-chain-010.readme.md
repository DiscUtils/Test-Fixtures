# vmdk-grd-chain-010

**Facts:** files `x.vmdk` (image, 131072 bytes), `p.vmdk` (parent, 131072 bytes). It is refused, or read as a disk of 64 MiB with 512-byte sectors: the parent's content at 0+65536; the disk's own content at 65536+65536; an error for every sector of 131072+66977792.

VMDK-GRD-CHAIN-010: Two links name each other as parent. A reader that does not remember the links it opened recurses until the stack overflows, or hangs.

**Two answers are right:** to refuse the disk, or the listing: A reader may open x and fail only reads of grains that neither link holds..

Confirmed by no outside reader. qemu-img: hangs (qemu-img did not end in 60 s). qemu-io: hangs (qemu-io did not end in 60 s). libvmdk: crashes (signal 11: ). 7zip: refuses (7-Zip reads no child disk, sound or not). No VMware program has read it.
