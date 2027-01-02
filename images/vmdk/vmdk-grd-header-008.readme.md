# vmdk-grd-header-008

**Facts:** files `disk.vmdk` (image, 73216 bytes). It is refused. It is no disk that opens.

VMDK-GRD-HEADER-008: gdOffset past the end of the file, all else sound. A reader that does not bound the directory read reads outside the file and crashes, or shows the whole disk as zeros.

Confirmed by libvmdk. qemu-img: not-detected (opens a disk of 67108864 bytes). qemu-io: not-detected (opens a disk of 67108864 bytes). 7zip: refuses (7-Zip reads no stream without a marker before its tables, sound or not). No VMware program has read it.
