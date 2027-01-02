# vmdk-dmg-extent-014

**Facts:** files `disk.vmdk` (image, 169 bytes), `disk-s001.vmdk` (extent, 393216 bytes), `disk-s002.vmdk` (extent, 393216 bytes), `disk-s003.vmdk` (extent, 262144 bytes). It is refused. It is no disk that opens.

VMDK-DMG-EXTENT-014: separate descriptor of a split disk cut in the middle of an extent line; later lines and the database are gone. skips the piece of a line, or reads past the end of the text for its closing quote, and shows a shorter disk as complete.

Confirmed by libvmdk, 7zip. qemu-img: not-detected (opens a disk of 2147483648 bytes). qemu-io: not-detected (opens a disk of 2147483648 bytes). No VMware program has read it.
