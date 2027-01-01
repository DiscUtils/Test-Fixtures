# iso9660-chk-vd-028

**Facts** (generated from the build log and the tally): an image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. ISO9660-CHK-VD-028: primary descriptor: standard identifier = 4344303032; primary descriptor: the bytes at 156 name the folder SUB = copy: the 32 bytes of the directory record of path /SUB in the plain tree; primary descriptor: its length = 22; primary descriptor: its identifier = 0100. The mistake it shows: Reads a foreign or damaged sector as a descriptor and returns a wrong root.

This does not hold here: Every descriptor of the volume descriptor sequence, the primary one and every one before the terminator, carries the standard identifier CD001.
