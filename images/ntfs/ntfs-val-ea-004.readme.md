# ntfs-val-ea-004

**Facts** (generated from the build log and the tally): an image.

An edit of ntfs-val-lnx-ea for NTFS-VAL-EA-004: the first extended attribute has a next offset of 0, which marks the last one. A right reader returns that attribute alone, as Windows Server 2025 does (its read-only chkdsk reports the entries behind it). One that takes 0 as a step does not come to an end, and one that works out the length itself shows entries that are not in the list.
