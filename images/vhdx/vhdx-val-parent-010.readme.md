# vhdx-val-parent-010

**Facts:** files `disk.vhdx` (image, 5242880 bytes), `base/parent.vhdx` (parent, 6291456 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the parent at 0+1048576; the content of the parent at 3145728+1048576; the content of the disk at 4194304+65536; zeros elsewhere.

**A full path:** the disk names its parent by a full Windows path alone, and the stored file has a placeholder there (`full_path` in the manifest). `lay-out.py` puts the real path in; or intercept the lookup, see `docs/using-the-sets.md`.

VHDX-VAL-PARENT-010: The locator has no relative_path; the parent is named by absolute_win32_path, beside a volume_path whose volume is gone. A reader that knows only relative_path finds no parent; its user sees a needless refusal, or a chain reported as broken.

Read by Windows Server 2025, with the data that was written.
