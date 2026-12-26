# udf-2k-block-edit

**Facts** (generated from the build log and the tally): a 8200 KiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. UDF-BLOCK-018: !udf:anchor.at256 & !udf:anchor.at_last & udf:anchor.at_candidate | udf:vol.anchor_searched & !udf:anchor.at256 & udf:vol.blocks_after_last_anchor>0. The mistake it shows: opens the volume without the anchor at block 4095 being used, and shows an empty or different tree instead of either refusing or reading the listed objects. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The disk goes on behind the end of the volume and the anchor at block 256 is gone, so the last anchor is not in the disk's last block. A reader finds it only when the user names the last block, as with the driver's `lastblock=` option.
