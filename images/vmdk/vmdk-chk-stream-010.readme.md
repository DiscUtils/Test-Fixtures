# vmdk-chk-stream-010

**Facts:** files `disk.vmdk` (image, 76800 bytes). It is a disk of 192 KiB with 512-byte sectors: the disk's own content at 0+65536; the disk's own content at 131072+65536; an error for every sector of 65536+65536.

VMDK-CHK-STREAM-010: One grain whose compressed data is sound and whose Adler-32 is wrong. A reader that ignores the zlib trailer hands out a grain that fails its checksum without a word.

**Two answers are right:** the listing, or: A reader that does not verify the zlib trailer may return grain 1 as 64 KiB of what was written.

Confirmed by qemu-img, qemu-io, libvmdk. qemu is the writer too. 7zip: refuses (7-Zip reads no stream without a marker before its tables, sound or not). No VMware program has read it.
