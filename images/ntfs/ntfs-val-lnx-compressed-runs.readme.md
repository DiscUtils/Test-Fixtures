# ntfs-val-lnx-compressed-runs

**Facts** (generated from the build log and the tally): a 16 MiB image.

A gap fixture for compression units that do not line up with runs: an incompressible file in a compressed folder was written in 5-cluster pieces, so its runs start inside units. A reader that decides per run whether data is compressed goes wrong here. All its units are stored raw. Windows Server 2025 reads it without error.
