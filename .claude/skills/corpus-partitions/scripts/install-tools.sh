#!/bin/bash
# Put the partition tools where the engine looks for them, /opt/corpus/tools/<name>-<version>/sbin, each with the .built mark that write-env.sh checks:
# the writers and readers that build-tools.sh made (util-linux, gptfdisk, parted, pdisk), and Ubuntu's grub-common and 7zip, whose packages are
# downloaded at the pin, checked and unpacked there, not installed. Two more of Ubuntu's programs only read images (readers.py): sleuthkit with its
# libraries, and disktype; no image depends on them, so env-partitions.tsv has no row for them. Then write /opt/corpus/env-partitions.tsv. Only new folders are made: one that
# is there with another mark stops the script. Run as root in WSL.
# Usage: install-tools.sh <folder of build-tools.sh>
set -euo pipefail
built=${1:?usage: install-tools.sh <folder of build-tools.sh>}
here=$(cd "$(dirname "$0")/../../corpus-host-setup/scripts" && pwd); . "$here/lib.sh"
for t in $(tools_of partitions); do
  pin "$t"; p=$TOOLSDIR/$t-$V
  if [ -d "$p" ]; then [ "$(cat "$p/.built" 2>/dev/null)" = "$(ident "$t")" ] || die "$p holds something else"; continue; fi
  new=$p.new; rm -rf "$new"; mkdir -p "$new/sbin"
  case "$t" in
    grub-common|7zip)
      d=$DL/$t-$V; mkdir -p "$d"
      [ -n "$(ls "$d"/*.deb 2>/dev/null)" ] || (cd "$d" && apt-get download "$t=$V" >/dev/null)
      [ "$(sha256sum "$d"/*.deb | cut -d' ' -f1)" = "$(tar_sha "$t")" ] || die "sha256 mismatch in $d"
      dpkg -x "$d"/*.deb "$new/root"
      if [ "$t" = 7zip ]; then printf '#!/bin/sh\nexec "${0%%/*}/../root/usr/lib/7zip/7z" "$@"\n' >"$new/sbin/7z"; chmod 755 "$new/sbin/7z"
      else ln -s ../root/usr/bin/grub-fstest "$new/sbin/grub-fstest"; fi ;;
    *) cp "$built/$t"/* "$new/sbin/" ;;
  esac
  for x in "$new"/sbin/*; do [ -x "$x" ] || die "$x is no program"; if ldd "$x" 2>/dev/null | grep "not found"; then die "$x lacks a library"; fi; done
  ident "$t" >"$new/.built"; mv "$new" "$p"; step "$p"
done

# readers <name> <version> <SHA-256 over the packages in the order given> <package=version ...>: programs that only readers.py runs
readers() {
  n=$1 v=$2 sum=$3; shift 3; p=$TOOLSDIR/$n-$v
  if [ -d "$p" ]; then [ "$(cat "$p/.built" 2>/dev/null)" = "sha256:$sum" ] || die "$p holds something else"; return; fi
  d=$DL/$n-$v; mkdir -p "$d"; for x in "$@"; do ls "$d/${x%%=*}"_*.deb >/dev/null 2>&1 || (cd "$d" && apt-get download "$x" >/dev/null); done
  have=$(for x in "$@"; do cat "$d/${x%%=*}"_*.deb; done | sha256sum | cut -d' ' -f1)
  [ "$have" = "$sum" ] || die "sha256 mismatch in $d: $have"
  new=$p.new; rm -rf "$new"; mkdir -p "$new/sbin"; for x in "$@"; do dpkg -x "$d/${x%%=*}"_*.deb "$new/root"; done
  for x in "$new"/root/usr/bin/*; do ln -s "../root/usr/bin/${x##*/}" "$new/sbin/"; done
  echo "sha256:$sum" >"$new/.built"; mv "$new" "$p"; step "$p"
}
readers sleuthkit 4.12.1+dfsg-1.1ubuntu2 c7aa6babdf81ffab2cec3d96773d278b6624333b3e76d6ae53d3dd302a2647c0 sleuthkit=4.12.1+dfsg-1.1ubuntu2 libtsk19t64=4.12.1+dfsg-1.1ubuntu2 \
  libafflib0t64=3.7.20-1.1ubuntu5 libewf2=20140814-1build3 libvhdi1=20210425-1build5 libvmdk1=20200926-2build5 libbfio1=20170123-6
readers disktype 9-12 a5c6e85b757bea286e0946498422fb65a3b7b408de99cefd184871da1841b9de disktype=9-12
exec bash "$here/write-env.sh" partitions
