# vmdk-grd-header-018

**Facts:** files `disk.vmdk` (image, 196608 bytes). It is refused, or read as a disk of 64 MiB with 512-byte sectors: the disk's own content at 0+65536; the disk's own content at 1048576+65536; zeros elsewhere.

VMDK-GRD-HEADER-018: descriptorSize far larger than the file. A reader that allocates the descriptor buffer from the field runs out of memory or reads past the end of the file.

**Two answers are right:** to refuse the disk, or the listing: A reader may bound the descriptor by the file and read the disk as written..

Confirmed by libvmdk, 7zip. qemu-img: reads-as-valid (the lenient answer: every range as the listing says). qemu-io: reads-as-valid (the lenient answer: every range as the listing says). No VMware program has read it.
