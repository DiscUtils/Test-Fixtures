# reiser3-chk-super-022

**Facts** (generated from the build log and the tally): a 12 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. REISER3-CHK-SUPER-022: super s_hash_function_code 4. The mistake it shows: A reader that uses the hash code as an index without a check, or silently takes r5 for an unknown one, crashes or does not find listed names; its user sees a crash or missing files where a clear report is due.

The superblock of a volume with tea-hashed names holds hash function code 4, which names no function. A reader that uses the hash code as an index without a check, or silently takes r5 for an unknown one, crashes or does not find listed names; its user sees a crash or missing files where a clear report is due.
