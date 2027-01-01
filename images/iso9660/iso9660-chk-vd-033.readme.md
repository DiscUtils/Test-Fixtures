# iso9660-chk-vd-033

**Facts** (generated from the build log and the tally): an image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. ISO9660-CHK-VD-033: volume descriptor 3: the whole descriptor = copy: the 2048 bytes of sector 18 (the terminator) of the base; volume descriptor 2: the whole descriptor = copy: the 2048 bytes of sector 17 (the Joliet descriptor) of the base; volume descriptor 1: volume descriptor type, standard identifier, version and the rest = 04434430303101, then 00 fill. The mistake it shows: Takes the descriptor of reserved type 4 for one it knows, or stops the scan there and misses the Joliet descriptor after it, so it lists the plain tree or nothing. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The unknown volume descriptor type check of ISO 9660: a descriptor of the reserved type 4 (ecma-119 9.1.2) stands between the primary and the Joliet descriptor. A strict reader refuses the disc, as libarchive does; a lenient one passes over it and lists the Joliet tree, as Linux does. An unknown type and an unknown version (ISO9660-CHK-VD-029) are two checks.
