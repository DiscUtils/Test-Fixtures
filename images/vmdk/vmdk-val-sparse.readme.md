# vmdk-val-sparse

**Facts:** files `disk.vmdk` (image, 327680 bytes). It is a disk of 64 MiB with 512-byte sectors: the disk's own content at 0+65536; the disk's own content at 131072+65536; the disk's own content at 1048576+65536; the disk's own content at 67092480+16384; zeros elsewhere.

VMDK-VAL-CHAIN-001: A base disk has parentCID=ffffffff and no parentFileNameHint. A reader that takes any parentCID for a link, or cannot parse a value above 7fffffff, looks for a parent and refuses a base disk.

VMDK-VAL-DESCRIPTOR-003: one sparse extent file with its descriptor embedded. looks for a descriptor only in a text file of its own and refuses the most common disk.

VMDK-VAL-DESCRIPTOR-006: cylinders x heads x sectors is less than the sum of the extent sizes (cylinders rounded down). takes the disk size from the geometry and cuts the end of the disk.

VMDK-VAL-GRAIN-001: A base disk with entries of 0 beside written grains. A reader that takes 0 as a sector number returns the header bytes instead of zeros.

VMDK-VAL-GRAIN-006: Grains stored in the order written, not in guest order. A reader that assumes grains follow one another in guest order returns data of the wrong grain.

Confirmed by qemu-img, qemu-io, libvmdk, 7zip. qemu is the writer too. No VMware program has read it.
