# refs-dmg-boot-008

**Facts** (generated from the build log and the tally): an image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. REFS-DMG-BOOT-008: cut off at 1386872832 bytes, two thirds of the volume. The mistake it shows: A reader takes what lies behind the end for zeros, and its user gets zeros as file content without an error. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

A volume filled with files whose image was then cut off at two thirds; the metadata lies before the cut. Written by Windows Server 2025 in one job.
