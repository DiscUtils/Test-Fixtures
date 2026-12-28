# iso9660-inv-session-002

**Facts** (generated from the build log and the tally): an image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. ISO9660-INV-SESSION-002: put sector 48 80 8 both32 0. The mistake it shows: Steps by zero and reads the same session for ever: a hang. The chain starts at block 32; a session header with size 0 leaves the position at 32, a multiple of the 32-block alignment, while it stays below the image size, so the loop adds the same entry without end (libisoburn: xorriso -indev did not finish within 60 s). The right answer ends in bounded time: the walk stops there, and the disc is listed from the descriptors at sector 16, which are unchanged and name no part of the broken set: keep.txt 5000 bytes K, same.txt 4000 bytes B, new.txt 200 bytes N. The rule stands because a reader loops. Linux differs: not-detected, it does not step through sessions and lists sector 16; with -o sbsec. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

This does not hold here: The Volume Space Size of each session's primary volume descriptor is not 0, so that stepping from the start of a session by it moves forward.
