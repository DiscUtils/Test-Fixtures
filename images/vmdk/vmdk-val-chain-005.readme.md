# vmdk-val-chain-005

**Facts:** files `c/x.vmdk` (image, 262144 bytes), `p.vmdk` (parent, 262144 bytes), `c/p.vmdk` (decoy, 262144 bytes). It is a disk of 64 MiB with 512-byte sectors: the parent's content at 0+65536; the disk's own content at 65536+65536; the disk's own content at 33554432+4096; the parent's content at 33558528+61440; the disk's own content at 50331648+65536; zeros elsewhere.

VMDK-VAL-CHAIN-005: The hint is a relative path with .. or a subfolder; a different disk of the same file name lies beside the child. A reader that keeps only the last part of the name misses the parent or opens the wrong neighbour.

VMDK-VAL-GRAIN-002: A delta disk with entries of 0 over data of the parent. A reader that zero-fills absent grains of a child shows zeros instead of the parent's data.

Confirmed by qemu-img, qemu-io, libvmdk. qemu is the writer too. 7zip: refuses (7-Zip reads no child disk, sound or not). No VMware program has read it.
