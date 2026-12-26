# LVM2: cases and invariants no fixture holds

Every live case without an image of its own, with the reason. A person reviews this list (corpus-build, "Done means").

## Cases

- LVM-CACHE-089: needs about 33 million cache blocks (1 TiB of cache data) or a 16 GiB metadata device for a three-level array.
- LVM-CACHE-243: needs cache_restore of thin-provisioning-tools 1.0.3, not on the build machine.
- LVM-CACHE-244: needs cache_restore of thin-provisioning-tools 1.0.3, not on the build machine.
- LVM-INTEG-040: the rule finds only a bit above 32768 sectors, a raise from the default, which with 4-byte tags and a journal of one section needs more than 11 TiB. Tried on a sparse 12 TiB disk with a table made with `dmsetup`, not by lvm2: the kernel wrote 65536 and 1.3 MB were real, but unpacking the stored image reads the whole disk and had not finished after 4.5 minutes (about 20 minutes, from 10 s per 100 GiB). The record's own route (20 GiB, `sectors_per_bit` 1) raises 1 sector to 2, which the rule does not find: the rule is narrower than the record. The form itself stands in 1 image(s) (`checklist.tsv`); what is missing is the named writer or state.
- LVM-LABEL-008: needs a disk with 4096-byte logical sectors (loop --sector-size), which the recipe language cannot ask for.
- LVM-LABEL-027: needs s390x with a CDL-formatted DASD.
- LVM-LV-109: the release that writes the form (2.00.15, vgconvert) also stores a system ID of host name and time, and current lvm2 then skips the group; the record expects a reader that takes it.
- LVM-MDA-146: needs lvm2 2.02.83 on a big-endian host.
- LVM-PVHDR-111: device_id_type loop_file holds the path of a loop device and its backing file: the VM attaches disks, no loop device over a named file.
- LVM-RAID-166: needs mdadm and a native md array, which is no LVM form.
- LVM-RAID-296: needs a journal that reclaims past sector 0 with discard: no step makes the kernel do it at a known place.
- LVM-THIN-296: needs thin_restore of thin-provisioning-tools 1.0.3, not on the build machine.
- LVM-THIN-297: needs thin_restore v1.0.3 on a big-endian host.
- LVM-VDO-079: thread counts at their maxima are table parameters, not something on the disk.
- LVM-VDO-132: needs a 256 TiB data volume.
- LVM-VDO-133: a volume of 4 PiB needs 6.8 GiB of memory in the VM (lvm2 refuses to start it), and no reader can hash it.
- LVM-VDO-139: a converted index moves every region and changes the geometry; a volume with an odd number of chapters has no writer here, and no reader of the data looks at the index.
- LVM-VDO-152: a chapter index page overflows only for particular name distributions, which no command forces.
- LVM-VDO-318: needs an index made by the UDS library of vdo 6.1.0.61: no tool writes one, a program of our own would have to be linked with it.
- LVM-VDO-335: needs blocks with colliding murmurhash3 names (a birthday search over 2^40): no tool makes them.
- LVM-VDO-337: filler records need two index zones, so four CPUs in the VM (vdo indexer), and the engine starts one; only a reader of the deduplication index sees them.
- LVM-VDO-338: more than 1024 closed chapters need over 256 GiB of distinct data.
- LVM-VDO-347: three closed chapters need 832 MiB of distinct blocks, for an index that no reader of the data looks at.
- LVM-WCACHE-014: needs persistent memory (nvdimm) and the pmem driver on the build VM.

## Invariants

Every live invariant has an image, and so has each of the 369 breaks that need one. A further break marked `variant` in `break-order.tsv` fails as another one of its rule does and has none.

One valid form of LVM-INV-SEG-024 has no image: a volume named pvmove0 with segment_count = 0, which the rule allows. lvm2 2.03.05 refuses such a group and `lvs -a` of 2.03.44 crashes on it, so there is no reference answer to record.
