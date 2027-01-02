# vhd-val-parent-002

**Facts:** files `disk.vhd` (image, 2117632 bytes), `base/parent.vhd` (parent, 2109440 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the parent at 0+2097152; the content of the disk at 4194304+65536; zeros elsewhere.

**A full path:** the disk names its parent by a full Windows path alone, and the stored file has a placeholder there (`full_path` in the manifest). `lay-out.py` puts the real path in; or intercept the lookup, see `docs/using-the-sets.md`.

VHD-VAL-PARENT-002: The only locator is W2ku with a full path, no W2ru; the parent lies in another folder than the child, which only this path names. A reader that reads only W2ru, or looks only beside the child, finds no parent and refuses the disk although the file names it.

Read by Windows Server 2025, with the data that was written.
