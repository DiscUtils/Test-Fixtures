# ntfs-grd-name-018

**Facts** (generated from the build log and the tally): an image.

An edit of ntfs-val-lnx-names for NTFS-GRD-NAME-018: one name of /cases/NTFS-NAME-005 holds a slash (colon/x), in the index entry and in the file record alike, so the slash is the one thing wrong. The document of the format allows no slash in a name, so a right reader refuses the entry or lists it as stored without making a path of it. A reader that joins names to paths looks for a folder `colon` and loses the file. Windows Server 2025 lists it and reads it by its number.
