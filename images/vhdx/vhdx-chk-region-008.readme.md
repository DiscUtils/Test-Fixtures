# vhdx-chk-region-008

**Facts:** files `disk.vhdx` (image, 7340032 bytes). It is no disk that opens.

**Refused:** the whole disk: a required region is not understood.

VHDX-CHK-REGION-008: One more entry with an unknown GUID and Required 1. A reader that ignores Required opens a disk whose meaning it does not know and may return wrong data without a report.

Read by Windows Server 2025, with an error, as expected.
