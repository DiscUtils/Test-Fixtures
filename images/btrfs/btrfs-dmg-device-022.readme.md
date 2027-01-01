# btrfs-dmg-device-022

**Facts** (generated from the build log and the tally): a 128 MiB image.

The super block counts two devices and the volume has one. That is what older kernels left when the power went during the removal of a device: the item of the device was gone, and the number was to follow with the next commit. All data are on the one disk. Linux counts the items, warns and goes on; a reader that waits for the second disk refuses a volume that is whole.
