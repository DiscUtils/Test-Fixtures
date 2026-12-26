# fat-inv-bpb-007-b0

**Facts** (generated from the build log and the tally): a 1440 KiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. FAT-INV-BPB-007: set bpb+sectors16 2882; fat 2849 eoc; fat clus:/cases/FAT-INV-BPB-007/FAR.TXT:0 0; start /cases/FAT-INV-BPB-007/FAR.TXT 2849. The mistake it shows: gives zeros for what lies behind the end of the disk (disk-end-zeros: FAR.TXT: error None for behind the end of the disk). That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The volume is two sectors longer than its disk, and a file lies in the last cluster. What a careless reader does with it: gives zeros for what lies behind the end of the disk.
