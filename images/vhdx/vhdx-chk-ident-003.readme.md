# vhdx-chk-ident-003

**Facts:** files `disk.vhdx` (image, 6291456 bytes). It is no disk that opens.

**Refused:** the whole disk: the file does not say that it is a VHDX.

VHDX-CHK-IDENT-003: The first 8 bytes are not vhdxfile, and all behind them is laid out as a sound VHDX. A reader that does not check the signature takes a file of another kind for a VHDX and shows a disk of it.

Read by Windows Server 2025, with an error, as expected.
