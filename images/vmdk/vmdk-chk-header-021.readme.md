# vmdk-chk-header-021

**Facts:** files `disk.vmdk` (image, 73216 bytes). It is refused, or read as a disk of 64 MiB with 512-byte sectors: an error for every sector of 0+65536; an error for every sector of 1048576+65536; zeros elsewhere.

VMDK-CHK-HEADER-021: compressAlgorithm 2 with the compressed flag. A reader that takes every other value as deflate or as none returns garbage instead of refusing.

**Two answers are right:** to refuse the disk, or the listing: A reader may open the disk and fail each read of a compressed grain..

Confirmed by libvmdk. qemu-img: not-detected (differs: 0+65536 no error but data; 1048576+65536 no error but data). qemu-io: not-detected (differs: 0+65536 no error but data; 1048576+65536 no error but data). 7zip: refuses (7-Zip reads no stream without a marker before its tables, sound or not). No VMware program has read it.
