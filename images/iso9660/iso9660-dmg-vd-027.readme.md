# iso9660-dmg-vd-027

**Facts** (generated from the build log and the tally): an image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. ISO9660-DMG-VD-027: put volume descriptor 1 0 2048 00 fill. The mistake it shows: Scans on into data or past the end of the image: hang, overread, or an error instead of the listing. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

This does not hold here: The volume descriptor sequence ends with a volume descriptor set terminator (type 255, identifier CD001).
