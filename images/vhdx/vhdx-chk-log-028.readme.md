# vhdx-chk-log-028

**Facts:** files `disk.vhdx` (image, 8388608 bytes). It is no disk that opens.

**Refused:** the open: a non-zero LogVersion with a non-zero LogGuid must not be processed.

VHDX-CHK-LOG-028: The current header has LogVersion 1 and a non-zero LogGuid, and the log holds a sequence that is well formed by version 0; all checksums are right. A reader that ignores LogVersion replays a log format that it does not know, and its user gets metadata built from misread entries without a warning.

Read by Windows Server 2025, with an error, as expected.
