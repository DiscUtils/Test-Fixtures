# fat-inv-bpb-007-b2

**Facts** (generated from the build log and the tally): a 1440 KiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. FAT-INV-BPB-007: move /cases/FAT-INV-BPB-007/D1 1 2000; move /cases/FAT-INV-BPB-007/FAR.TXT 0 2100; sectors 1500. The mistake it shows: gives zeros for what lies behind the end of the disk (disk-end-zeros: FAR.TXT: error None for behind the end of the disk); or lists D1 without an error although its second cluster is behind the end of the disk. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The disk ends inside the volume, between the two clusters of a folder and before the data of a file. What a careless reader does with it: refuses a volume that is larger than its disk; gives zeros for what lies behind the end of the disk.
