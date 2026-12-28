# exfat-boot-media-failure

**Facts** (generated from the build log and the tally): a 16 MiB image.

The volume is marked as having failed. What a careless reader does with it: refuses the volume, or reads the bit as VolumeDirty and reports a wrong state. Linux keeps the bit across writes (persistent) and never sets it; exfatprogs only defines it and relan ignores it, so no traced writer creates it (Windows may: unobserved). fsck.exfat neither tests nor changes it.
