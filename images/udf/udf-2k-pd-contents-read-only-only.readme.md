# udf-2k-pd-contents-read-only-only

**Facts** (generated from the build log and the tally): a 8 MiB image; UDF 2.01 (minimum read 2.01, minimum write 2.01, maximum write 2.01) with 2048-byte blocks; partition maps type1; a free space bitmap.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. UDF-PMAP-009: udf:pd.length & !udf:pd.contents=+NSR02 & !udf:pd.contents=+NSR03. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one. UDF-SPACE-035: udf:pd.length & !udf:pd.contents=+NSR02 & !udf:pd.contents=+NSR03. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The partition says that it holds something other than a UDF file system by name, while the files are all there. The driver opens it for reading only.
