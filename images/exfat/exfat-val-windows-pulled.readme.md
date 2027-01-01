# exfat-val-windows-pulled

**Facts** (generated from the build log and the tally): an image.

A second image of the valid-length and dirty-flag cases, made by Windows itself: the disk was pulled from a running Windows Server 2025 while files were held open, so VolumeDirty is set and several files have a ValidDataLength shorter than their DataLength over clusters that hold old non-zero bytes. A right reader mounts it, returns zeros past the valid length, and does not refuse the volume for the dirty flag.
