# vmdk-dmg-stream-008

**Facts:** files `disk.vmdk` (image, 72192 bytes). It is refused, or read as a disk of 64 MiB with 512-byte sectors: the disk's own content at 0+65536; given bytes at 33554432+65536; no right value for 33619968+33488896; zeros elsewhere.

VMDK-DMG-STREAM-008: The first header says directory at end, and the file ends after grains and earlier tables: no last table, directory, footer or end marker. A reader that does not check what stands at the footer's place takes a directory offset from unrelated bytes, or shows an empty disk of zeros instead of reporting that the directory is lost.

**Two answers are right:** to refuse the disk, or the listing: A recovery reader that walks the markers may return grain 0 and the grain at 32 MiB.

Confirmed by qemu-img, qemu-io, libvmdk, 7zip. qemu is the writer too. No VMware program has read it.
