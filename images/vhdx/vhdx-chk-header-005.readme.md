# vhdx-chk-header-005

**Facts:** files `disk.vhdx` (image, 6291456 bytes). It is no disk that opens.

**Refused:** the open: neither header may be processed with this specification.

VHDX-CHK-HEADER-005: Both headers carry Version 2 with right checksums. A reader that ignores Version processes a format it does not know and returns data it cannot vouch for.

Read by Windows Server 2025, with an error, as expected.
