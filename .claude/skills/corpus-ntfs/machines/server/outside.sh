#!/bin/sh
# Our reader of the records and the three outside readers over one volume image, as root in WSL; results beside the view, then the comparison.
#   outside.sh IMAGE VIEW SECTOR [compare.py check's options...]      e.g. outside.sh x.img x-ro.view.jsonl 512 --job J L --ignore F
# ntfs3 runs in the corpus' build VM on the pinned kernel (host/build-ntfs3-kernel.sh); READERS="sleuthkit libfsntfs" leaves it out.
set -eu
here=$(cd "$(dirname "$0")" && pwd); repo=$(cd "$here/../../../../.." && pwd); img=$1; view=$2; sector=$3; shift 3; out=${view%.view.jsonl}
work=$(mktemp -d /var/tmp/ntfs-outside.XXXXXX); cp --sparse=always "$img" "$work/v.img"; cp "$view" "$work/view.jsonl"; cp "$here/compare.py" "$here/../host/jobmodel.py" "$here/../host/rawntfs.py" "$work/"
failed() { echo "{\"reader\": \"$1\", \"failed\": \"it does not read the volume\"}" > "$work/$1.json"; }     # counts as a difference
before=$(sha256sum < "$work/v.img"); files=""
for r in ${READERS:-records sleuthkit libfsntfs ntfs3}; do
  case $r in
    none) continue ;;
    records|sleuthkit) python3 "$here/compare.py" outside $r "$work/v.img" "$work/view.jsonl" "$work/$r.json" || failed $r ;;
    libfsntfs) "$(ls -d ${LAB:-/home/*/ntfs-lab}/pyenv/bin/python | head -1)" "$here/compare.py" outside libfsntfs "$work/v.img" "$work/view.jsonl" "$work/$r.json" || failed $r ;;
    ntfs3) cat > "$work/vm.sh" <<X
mkdir -p /tmp/m; mount -t tmpfs none /tmp/m 2>/dev/null; mkdir -p /tmp/m/v
mount -t ntfs3 -o ro,iocharset=utf8 /dev/vda /tmp/m/v || { dmesg | tail -5; exit 9; }
python3 $work/compare.py outside mounted /tmp/m/v $work/view.jsonl /job/ntfs3.json; r=\$?; dmesg | grep -i ntfs3 | tail -5; umount /tmp/m/v; exit \$r
X
      # the VM's disk is a whole number of 4096 bytes: the copy gets zeros at its end, which no reader looks at
      cp --sparse=always "$work/v.img" "$work/vm.img"; truncate -s %4096 "$work/vm.img"
      sh "$repo/.claude/skills/corpus-base-setup/scripts/vm/vm-run.sh" --kernel 7.3-ntfs --sector-size "$sector" --disk "$work/vm.img" --keep-job "$work/job" -- sh "$work/vm.sh" || failed ntfs3
      [ -f "$work/$r.json" ] || cp "$work/job/ntfs3.json" "$work/$r.json" ;;
  esac
  cp "$work/$r.json" "$out.$r.json"; files="$files $out.$r.json"
done
[ "$(sha256sum < "$work/v.img")" = "$before" ] || { echo "a reader changed the image"; exit 3; }
rm -rf "$work"
python3 "$here/compare.py" check "$view" "$@" $files
