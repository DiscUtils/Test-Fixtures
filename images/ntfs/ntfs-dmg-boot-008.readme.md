# ntfs-dmg-boot-008

**Facts** (generated from the build log and the tally): a 10252 KiB image.

The image of ntfs-val-lnx-base cut at cluster 2563, inside the data of /cases/NTFS-DATA-004/subject: the volume opens and what lies behind the cut has to report an error, not zeros. Built from the stored base by truncation; Windows Server 2025 refuses the volume, as it asks for a partition as long as the boot sector says; ntfs-3g, ntfs3 and libfsntfs read what is there.
