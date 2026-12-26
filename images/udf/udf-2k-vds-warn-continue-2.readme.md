# udf-2k-vds-warn-continue-2

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. UDF-VDS-033: udf:lvd.domain_other. The mistake it shows: refuses a volume of another domain, or writes to it; it opens for reading only. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The volume follows the basic standard but does not claim to follow UDF. A reader can try it with the same rules, as the driver does.
