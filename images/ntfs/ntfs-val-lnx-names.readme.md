# ntfs-val-lnx-names

**Facts** (generated from the build log and the tally): a 16 MiB image.

Names that only a POSIX writer makes: a name in the POSIX namespace only, a Win32-and-DOS pair, names Win32 forbids and unpaired surrogates. It catches a reader that hides names by namespace, passes them through host path rules or decodes lone surrogates to U+FFFD, so that two or three files share one name. Windows returned the content of every file, which shows access by file number at least, not that each name opens by a Win32 path; read-only chkdsk reports the forbidden names as minor errors.
