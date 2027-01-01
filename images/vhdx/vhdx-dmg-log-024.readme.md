# vhdx-dmg-log-024

**Facts:** files `disk.vhdx` (image, 6815744 bytes). It is no disk that opens.

**Refused:** the open: the file is shorter than the head entry's FlushedFileOffset.

VHDX-DMG-LOG-024: The log holds a valid pending sequence, and the file ends below the head entry's FlushedFileOffset; the blocks behind the cut are gone, all that stood before the cut is whole. A reader that replays without comparing the file size grows the file again and shows a truncated disk as whole, and its user gets zeros for the lost blocks without a warning.

Read by Windows Server 2025, with an error, as expected.
