# vmdk-chk-header-003

**Facts:** files `disk.vmdk` (image, 196608 bytes). It is refused. It is no disk that opens.

VMDK-CHK-HEADER-003: Header version 4, all else sound. A reader that does not test the version reads a layout it does not know and returns data without a word.

Confirmed by qemu-img, qemu-io, 7zip. qemu is the writer too. libvmdk: not-detected (opens a disk of 67108864 bytes). No VMware program has read it.
