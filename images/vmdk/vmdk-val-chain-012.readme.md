# vmdk-val-chain-012

**Facts:** files `x.vmdk` (image, 589824 bytes), `p.vmdk` (parent, 512 bytes), `p-s001.vmdk` (extent, 458752 bytes), `p-s002.vmdk` (extent, 327680 bytes). It is a disk of 3 GiB with 512-byte sectors: the parent's content at 0+65536; the disk's own content at 65536+65536; the parent's content at 2147418112+131072; the disk's own content at 2147549184+65536; the parent's content at 2148532224+65536; zeros elsewhere.

VMDK-VAL-CHAIN-012: The extents of the parent end at other sectors than those of the child (single-file child over a split parent). A reader that reads through by extent number, or only into the first extent of the parent, returns wrong data behind the first boundary.

Confirmed by qemu-img, qemu-io, libvmdk. qemu is the writer too. 7zip: refuses (7-Zip reads no child disk, sound or not). No VMware program has read it.
