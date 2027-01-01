# iso9660-dmg-vd-031

**Facts** (generated from the build log and the tally): an image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. ISO9660-DMG-VD-031: volume descriptor 2: whole sector: the terminator moves here = copy: the 2048 bytes of sector 17 (the terminator) of the base; volume descriptor 1: whole sector: second primary descriptor = copy: the 2048 bytes of sector 16 (the primary descriptor) of the base; volume descriptor 1: root directory record: location of extent = both32 24. The mistake it shows: Takes the last primary descriptor silently and shows a root holding only A.TXT. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

This does not hold here: The volume descriptor sequence describes one primary volume descriptor: every recorded primary descriptor is an identical copy of it.
