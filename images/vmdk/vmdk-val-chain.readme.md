# vmdk-val-chain

**Facts:** files `x.vmdk` (image, 131072 bytes), `m.vmdk` (parent, 196608 bytes), `p.vmdk` (parent, 393216 bytes). It is a disk of 64 MiB with 512-byte sectors: the parent's content at 0+65536; the content of /middle at 65536+65536; the disk's own content at 131072+65536; the parent's content at 196608+65536; the parent's content at 50331648+65536; zeros elsewhere.

VMDK-VAL-CHAIN-002: CID and the child's parentCID are written without leading zeros, as qemu does (CID=1a2b3c). A reader that expects eight digits refuses the disk, or takes the line end into the value and reports a false mismatch.

VMDK-VAL-CHAIN-011: Base and two deltas, with grains held at each level and some sectors written at all three. A reader that looks only at the direct parent, or lets an older link win, returns zeros or stale data.

Confirmed by qemu-img, qemu-io, libvmdk. qemu is the writer too. 7zip: refuses (7-Zip reads no child disk, sound or not). No VMware program has read it.
