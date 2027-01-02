#!/bin/bash
# As root in WSL, from the repository root: read.sh 2016|2019|2022 SLUG...   lists staged disks (scripts/stage.py) with an older server, each disk and mode in a start of its own, since a
# server that refused one volume may refuse sound ones. Information only: Server 2025 is the reference reader and alone decides an answer.
# Leaves .corpus-work/refs/p2/older/SLUG-VERSION/: build.txt, view-MODE.jsonl or refused-MODE.txt, said-MODE.txt and, of the child, after.img (the bare volume as this server left it).
set -u; here=$(cd "$(dirname "$0")" && pwd); repo=$(cd "$here/../../../../.." && pwd); p2=$repo/.corpus-work/refs/p2; tool=$repo/../../machines/server2025/refs-tool/refsref.exe; v=$1; shift; bad=0
for s in "$@"; do
  o=$p2/older/$s-$v; mkdir -p "$o"; rm -f "$o"/*.txt "$o"/*.jsonl "$o/after.img"
  for m in ro child; do
    t=$(mktemp -d); cp "$p2/stage/$s.vhdx" "$t/disk.vhdx"; echo "$s" > "$t/slug.txt"; echo $m > "$t/mode.txt"; cp "$here/body-read.ps1" "$t/refs-read-$s-$m.ps1"
    python3 "$repo/.corpus-work/refs/servers/server.py" run "$v" "$t/refs-read-$s-$m.ps1" $([ $m = child ] && echo --disk 1500M) --file "$tool" --file "$t/disk.vhdx" --file "$t/slug.txt" --file "$t/mode.txt" --limit 600 > "$t/said" 2>&1
    run=$(head -n 1 "$t/said"); tr -d '\r' < "$run/serial.log" > "$o/said-$m.txt"; grep '^build' "$o/said-$m.txt" | cut -d' ' -f2 > "$o/build.txt"
    if grep -q '^code 0' "$o/said-$m.txt"; then cp "$run/out/view.jsonl" "$o/view-$m.jsonl"; else grep -E 'cannot|ERROR|limit' "$o/said-$m.txt" | head -n 1 > "$o/refused-$m.txt"; [ -s "$o/refused-$m.txt" ] || tail -n 3 "$o/said-$m.txt" | tr '\n' ' ' > "$o/refused-$m.txt"; fi
    [ $m = child ] && [ -f "$run/T0.img" ] && dd if="$run/T0.img" of="$o/after.img" bs=1M skip=1 conv=sparse status=none && truncate -s $(($(stat -c %s "$o/after.img") / 65536 * 65536)) "$o/after.img"
    grep -q '^image unchanged' "$o/said-$m.txt" || { echo "$s $m: no clean end"; bad=1; }
    echo "== $s on $v, $m: $(grep -E '^(build|evaluation|version|disk read|volume|refsinfo: .*[Vv]ersion|code|event|copied|FAILED)' "$o/said-$m.txt" | tr '\n' ';' | cut -c1-900)"; rm -rf "$t"; rm -f "$run/T0.img"
  done
done; exit $bad
