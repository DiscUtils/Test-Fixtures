# lvm-inv-pvhdr-006

**Facts** (generated from the build log and the tally): a 100 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. LVM-INV-PVHDR-006: pv_header of PV 0: entries 1 to 26 of the data-area list: offset = le64:0x100000, so the list does not end in the label sector; bytes 1032 and 1040 of the disk: le64:4096 and le64:1044480, the metadata area behind the list's end. The mistake it shows: Takes a list of data areas that does not end in the label sector, and finds its end and the metadata list in the next one: vg/lv0 is read. The driver refuses the disk. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Takes a list of data areas that does not end in the label sector. The driver refuses the disk.
