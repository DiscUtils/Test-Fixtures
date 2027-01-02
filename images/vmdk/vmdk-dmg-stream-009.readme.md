# vmdk-dmg-stream-009

**Facts:** files `disk.vmdk` (image, 76800 bytes). It is a disk of 192 KiB with 512-byte sectors: the disk's own content at 0+65536; the disk's own content at 131072+65536; an error for every sector of 65536+65536.

VMDK-DMG-STREAM-009: The first sector of one compressed grain is zero, so its marker has size 0; its GTE still points there, all else is sound. A reader takes size 0 for an empty grain and returns zeros in silence, or refuses every grain of that table instead of one.

Confirmed by qemu-img, qemu-io, libvmdk. qemu is the writer too. 7zip: refuses (7-Zip reads no stream without a marker before its tables, sound or not). No VMware program has read it.
