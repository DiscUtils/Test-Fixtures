# vhd-val-parent-008

**Facts:** files `disk.vhd` (image, 5120 bytes), `parent.vhd` (parent, 2100224 bytes). It is a disk of 8 MiB with 512-byte sectors: the content of the parent at 0+2097152; zeros elsewhere.

VHD-VAL-PARENT-008: A vhd-util snapshot: slot 0 is MacX with file://./parent.vhd in UTF-8, then W2ku and W2ru, both with the relative path .\parent.vhd. A reader that decodes the first locator without testing its platform code reads the URL as a UTF-16 path and reports the parent as missing.

Read by Windows Server 2025, with the data that was written.
