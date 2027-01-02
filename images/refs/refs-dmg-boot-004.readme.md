# refs-dmg-boot-004

**Facts** (generated from the build log and the tally): an image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. REFS-DMG-BOOT-004: boot-lost. The mistake it shows: A reader takes its sizes from a sector that it did not check, and its user gets a crash or an empty volume instead of a refusal. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Sector 0 of the volume made zero; its copy is whole. It starts from refs-val-base; a reader with the mistake: a reader takes its sizes from a sector that it did not check, and its user gets a crash or an empty volume instead of a refusal.
