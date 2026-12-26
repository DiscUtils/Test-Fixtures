# lvm-inv-text-006

**Facts** (generated from the build log and the tally): a 100 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. LVM-INV-TEXT-006: lvm2_text_metadata of VG vg: vg section = vg { ... } (from 'vg {' through its closing '}' LF) -> (removed). The mistake it shows: Shows a volume although the text has no section of a group. The disk has one area with one text, so there is no other to fall back on. The driver shows nothing. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Shows a volume although the text has no section of a group. The disk has one area with one text, so there is no other to fall back on. The driver shows nothing.
