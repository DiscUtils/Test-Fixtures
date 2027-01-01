# ntfs-chk-attr-004

**Facts** (generated from the build log and the tally): an image.

An edit of ntfs-val-lnx-base for NTFS-CHK-ATTR-004: a named data attribute gets a type code NTFS does not know. It exists to catch a reader that refuses the file or volume there. Windows Server 2025 steps over it: the file keeps its content and first stream, and the retyped stream is gone.
