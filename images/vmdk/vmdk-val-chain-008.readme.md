# vmdk-val-chain-008

**Facts:** files `x.vmdk` (image, 131072 bytes), `p a=1#.vmdk` (parent, 131072 bytes). It is a disk of 64 MiB with 512-byte sectors: the parent's content at 0+65536; the disk's own content at 65536+65536; zeros elsewhere.

VMDK-VAL-CHAIN-008: The parent's file name holds a space, = and #. A reader that splits the line at every = or blank, or cuts at #, asks for a file that does not exist.

Confirmed by qemu-img, qemu-io, libvmdk. qemu is the writer too. 7zip: refuses (7-Zip reads no child disk, sound or not). No VMware program has read it.
