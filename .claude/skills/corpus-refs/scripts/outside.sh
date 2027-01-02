#!/bin/bash
# The outside readers on raw volumes (WSL, as root): outside.sh [-r NAME]... SLUG|FILE...   at most three at a time
# A slug is $RAW/SLUG.img (host.sh stage) and its results go to .corpus-work/refs/p2/outside/SLUG/READER.jsonl; a file's go to outside/<its folder's name>-<its name>/.
set -u
RAW=${RAW:-/root/refs-raw}; here=$(cd "$(dirname "$0")" && pwd); out=$here/../../../../.corpus-work/refs/p2/outside; readers=()
while [ "${1:-}" = -r ]; do readers+=("$2"); shift 2; done
for s in "$@"; do
  if [ -f "$RAW/$s.img" ]; then i=$RAW/$s.img; o=$out/$s; else i=$s; o=$out/$(basename "$(dirname "$s")")-$(basename "$s" .img); cp --sparse=always "$s" /root/refs-raw/"$(basename "$o")".img; i=/root/refs-raw/$(basename "$o").img; fi
  while [ "$(jobs -rp | wc -l)" -ge 3 ]; do wait -n; done
  ( t=$(date +%s); mkdir -p "$o"; sh "$here/readers/read.sh" "$i" "$o" ${readers[@]+"${readers[@]}"} > "$o/run.txt" 2>&1; e=$?; echo "$(basename "$o"): exit $e, $(( $(date +%s) - t )) s, $(cd "$o" && wc -l -- *.jsonl 2>/dev/null | grep -v total | tr -s ' \n' ' ')" ) &
done
wait
