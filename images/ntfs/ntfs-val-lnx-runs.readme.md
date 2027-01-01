# ntfs-val-lnx-runs

**Facts** (generated from the build log and the tally): a 256 MiB image.

A gap fixture for data runs with wide fields: the one run of /cases/NTFS-DATA-002/subject has a 3-byte length field with a nonzero top byte and a 3-byte offset field. A reader that decodes only 1 or 2 bytes of either field gets a short file or other clusters. It is large for this set because the length needs a run of more than 65535 clusters. Windows Server 2025 reads it without error.
