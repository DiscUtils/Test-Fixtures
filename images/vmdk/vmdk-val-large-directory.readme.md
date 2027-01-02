# vmdk-val-large-directory

**Facts:** files `disk.vmdk` (image, 1245184 bytes). It is a disk of 8 GiB with 512-byte sectors: the disk's own content at 0+65536; the disk's own content at 4294967296+65536; zeros elsewhere.

VMDK-VAL-GRAIN-013: A disk above 4 GiB, more than 128 directory entries, with data behind 4 GiB. A reader that reads one directory sector shows everything behind 4 GiB as zeros, or fails.

Confirmed by qemu-img, qemu-io, libvmdk, 7zip. qemu is the writer too. No VMware program has read it.
