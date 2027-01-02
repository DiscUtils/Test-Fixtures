# vmdk-val-split-sparse

**Facts:** files `disk.vmdk` (image, 512 bytes), `disk-s001.vmdk` (extent, 393216 bytes), `disk-s002.vmdk` (extent, 131072 bytes). It is a disk of 2100 MiB with 512-byte sectors: the disk's own content at 1048576+65536; the disk's own content at 2148532224+65536; zeros elsewhere.

VMDK-VAL-EXTENT-002: split sparse disk with data in the second extent. looks up the grain directory by the sector of the disk instead of the sector of the extent (or reads only the first extent) and shows zeros or wrong data.

Confirmed by qemu-img, qemu-io, libvmdk, 7zip. qemu is the writer too. No VMware program has read it.
