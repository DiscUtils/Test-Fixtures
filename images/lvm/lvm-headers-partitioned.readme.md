# lvm-headers-partitioned

**Facts** (generated from the build log and the tally): a 100 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. LVM-PVHDR-068: lvm:sig.mbr & !lvm:sig.mbr_bad_flag & !lvm:sig.pmbr | lvm:sig.gpt. The mistake it shows: Shows the group with other data, or an entry of the partition table as a PV. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

A labelled PV that also carries an MBR with one entry. lvm2 takes the disk for a partitioned one and lists no group, although the label and the group's text are whole.
