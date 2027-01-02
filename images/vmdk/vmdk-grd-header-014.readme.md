# vmdk-grd-header-014

**Facts:** files `disk.vmdk` (image, 196608 bytes). It is refused. It is no disk that opens.

VMDK-GRD-HEADER-014: grainSize 0, all else sound. A reader that divides by the grain size without a check crashes.

Confirmed by qemu-img, qemu-io, libvmdk, 7zip. qemu is the writer too. No VMware program has read it.
