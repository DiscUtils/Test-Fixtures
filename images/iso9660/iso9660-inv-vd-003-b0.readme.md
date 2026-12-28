# iso9660-inv-vd-003-b0

**Facts** (generated from the build log and the tally): an image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. ISO9660-INV-VD-003: put primary descriptor 1 5 4344303032 + put primary descriptor 156 32 copy: the 32 bytes of the directory record of path /SUB in the plain tree + put primary descriptor 156 1 22 + put primary descriptor 188 2 0100. The mistake it shows: Reads a foreign or damaged sector as a descriptor and returns a wrong root. ecma-119 9.1.3 (the identifier shall be CD001). A sector with another identifier is not a volume descriptor of this standard. Element 0: no primary is left, so both refuse (Linux, libarchive, NetBSD and libisofs refuse as well). Element 1: a lenient reader passes over the foreign sector and lists the plain tree of the primary, with the names that tree records; a reader that ignores the identifier lists the Joliet names. Linux: refuses element 0; element 1 not-detected: it passes over the sector and lists the plain tree (A to Z lowered). libarchive rejects element 1 and NetBSD fails its mount; libisofs checks no ident.

This does not hold here: Every descriptor of the volume descriptor sequence, the primary one and every one before the terminator, carries the standard identifier CD001.
