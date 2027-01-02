# reiser3-chk-super-008

**Facts** (generated from the build log and the tally): a 64 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. REISER3-CHK-SUPER-008: super s_magic zero:10. The mistake it shows: A reader that does not check the magic at both places opens a volume that is not ReiserFS; its user sees garbage instead of a refusal.

A volume whose superblock at byte 65536 has ten zero bytes for a magic, with no magic at byte 8192 either. A reader that does not check the magic at both places opens a volume that is not ReiserFS; its user sees garbage instead of a refusal.
