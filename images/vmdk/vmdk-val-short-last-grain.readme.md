# vmdk-val-short-last-grain

**Facts:** files `disk.vmdk` (image, 17920 bytes). It is a disk of 1028 KiB with 512-byte sectors: the disk's own content at 0+65536; the disk's own content at 1048576+4096; zeros elsewhere.

VMDK-VAL-GRAIN-012: The last grain of a stream inflates to less than a grain because the capacity ends inside it. A reader that requires a full grain from the inflate reports corruption for a sound disk.

Confirmed by qemu-img, qemu-io, libvmdk. 7zip: refuses (7-Zip reads no stream without a marker before its tables, sound or not). No VMware program has read it.
