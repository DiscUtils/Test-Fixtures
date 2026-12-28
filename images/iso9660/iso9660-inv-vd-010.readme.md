# iso9660-inv-vd-010

**Facts** (generated from the build log and the tally): an image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. ISO9660-INV-VD-010: put volume descriptor 1 0 2048 copy: the 2048 bytes of sector 18 (the terminator) of the base + put volume descriptor 1 6 1 02 + put volume descriptor 2 0 2048 copy: the 2048 bytes of sector 17 (the Joliet descriptor) of the base. The mistake it shows: Does not take it for a terminator and rejects the disc or reads on into data, though the type byte ends the set: here it finds a Joliet descriptor behind the set and lists its tree. ecma-119 9.3.4. A strict reader reports it; a lenient one takes the type 255 sector with CD001 as the terminator and lists the primary tree, as the set has no Joliet descriptor. Non-zero bytes after the version field are a writer's past form, case ISO9660-VD-016, and no part of this rule. Linux differs: not-detected, it stops at type 255 and does not read the version. libarchive does not take such a sector for a terminator and rejects the image; libisofs ends the set on the type alone. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

This does not hold here: The volume descriptor set terminator has volume descriptor version 1.
