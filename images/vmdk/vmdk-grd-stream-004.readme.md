# vmdk-grd-stream-004

**Facts:** files `disk.vmdk` (image, 76800 bytes). It is a disk of 192 KiB with 512-byte sectors: the disk's own content at 0+65536; the disk's own content at 131072+65536; an error for every sector of 65536+65536.

VMDK-GRD-STREAM-004: The size in one grain marker is near 4 GiB and runs far past the end of the file; all else is sound. A reader that trusts the size allocates gigabytes or reads outside the file.

Confirmed by qemu-img, qemu-io, libvmdk. qemu is the writer too. 7zip: refuses (7-Zip reads no stream without a marker before its tables, sound or not). No VMware program has read it.
