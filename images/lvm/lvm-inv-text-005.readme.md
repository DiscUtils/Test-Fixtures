# lvm-inv-text-005

**Facts** (generated from the build log and the tally): a 64 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. LVM-INV-TEXT-005: lvm2_text_metadata of VG vg: logical_volumes/lv0/segment1/stripes = [ "pv0", 0 ] -> [ "pv0", 18446744073709551618 ] (2^64 + 2). The mistake it shows: Keeps the low 64 bits of the number: lv0 begins at extent 2 and reads as an earlier volume. The driver refuses the text. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Keeps the low 64 bits of the number: lv0 begins at extent 2 and reads as an earlier volume. The driver refuses the text.
