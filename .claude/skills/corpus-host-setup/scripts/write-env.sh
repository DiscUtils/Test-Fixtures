#!/bin/sh
# Usage: write-env.sh [<fs>...]   (none: all)
# Write /opt/corpus/env-<fs>.tsv for fat, squashfs, udf, xfs, lvm, btrfs, exfat, iso9660 and ntfs, in the format of /opt/corpus/env.tsv (tab-separated:
# name, version, then its values): the `linux` row (version 7.3-all, what vm-run.sh --kernel takes; tarball SHA-256, folder,
# config SHA-256), one row per tool (version, prefix, commit or tarball SHA-256), for SquashFS the pinned Ubuntu compression
# libraries (version, folder), and `wsl-kernel`. Fails, writing nothing for that format, when something is missing or not at
# its pin. env.tsv is not touched.
set -eu
here=$(cd "$(dirname "$0")" && pwd); . "$here/lib.sh"
RC=0
[ $# -gt 0 ] || set -- fat squashfs udf xfs lvm btrfs exfat iso9660 ntfs
for fs in "$@"; do
  f=$ROOT/env-$fs.tsv
  if env_rows "$fs" >"$f.new"; then mv "$f.new" "$f"; step "$f"; else rm -f "$f.new"; step "$f: NOT written"; RC=1; fi
done
exit $RC
