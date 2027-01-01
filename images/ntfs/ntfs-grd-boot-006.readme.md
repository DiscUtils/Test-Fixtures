# ntfs-grd-boot-006

**Facts** (generated from the build log and the tally): a 20 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. NTFS-GRD-BOOT-006: grown to 20 MiB; MFT start cluster 4096; decoy records and data planted from cluster 4096. The mistake it shows: a reader that does not bound the start cluster reads the planted MFT past the volume and returns the decoy text as the content of /small.bin, where a right reader refuses the volume.

An edit of ntfs-val-lnx-base for NTFS-GRD-BOOT-006: the MFT start lies past the volume, inside a larger image where planted records and decoy text are waiting. A reader without the bound returns the decoy as the content of /small.bin. Windows Server 2025 refuses the volume. The boot sector copy stays at the volume end, not at the end of the image.
