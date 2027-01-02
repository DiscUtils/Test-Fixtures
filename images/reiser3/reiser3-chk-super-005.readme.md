# reiser3-chk-super-005

**Facts** (generated from the build log and the tally): a 12 MiB image.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. REISER3-CHK-SUPER-005: super s_version 1. The mistake it shows: A reader that does not check s_version under the magic ReIsEr3Fs guesses a format for an unknown version; its user sees wrong content where a refusal is due.

The superblock has the magic ReIsEr3Fs and s_version 1, which is neither 0 nor 2. A reader that does not check s_version under the magic ReIsEr3Fs guesses a format for an unknown version; its user sees wrong content where a refusal is due.
