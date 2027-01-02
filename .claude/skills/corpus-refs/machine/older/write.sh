#!/bin/bash
# As root in WSL, from the repository root: write.sh SLUG...   writes the volumes of designs whose server.machine is 2016, 2019 or 2022, by .corpus-work/refs/servers/server.py.
# Leaves .corpus-work/refs/p2/images/SLUG.img and .log; of a design with two machines (server.then) the first part, as SLUG.first.img and .log.
set -u; here=$(cd "$(dirname "$0")" && pwd); repo=$(cd "$here/../../../../.." && pwd); out=$repo/.corpus-work/refs/p2/images; tool=$repo/../../machines/server2025/refs-tool/refsref.exe; bad=0
for s in "$@"; do
  d=$repo/catalog/refs/designs/$s.json; t=$(mktemp -d); get() { python3 -c "import json,sys; d=json.load(open(sys.argv[1])); print(eval(sys.argv[2]))" "$d" "$1"; }
  v=$(get 'd["server"]["machine"]'); end=$(get '"first" if d["server"].get("then") else d["server"]["end"]'); name=$s; [ "$end" = first ] && name=$s.first
  cp "$repo/$(get 'd["closed"]["job"]')" "$t/steps.job"; echo "$end" > "$t/end.txt"; echo "$s" > "$t/slug.txt"; cp "$here/body.ps1" "$t/refs-p2-$s.ps1"
  python3 "$repo/.corpus-work/refs/servers/server.py" run "$v" "$t/refs-p2-$s.ps1" --disk "$(get 'str(d["server"]["bytes"] >> 20) + "M"')" --file "$tool" --file "$t/steps.job" --file "$t/end.txt" --file "$t/slug.txt" --limit 900 > "$t/said" 2>&1; e=$?
  run=$(head -n 1 "$t/said"); rm -f "$out/$name.img" "$out/$name.log"
  if [ $e = 0 ]; then
    python3 - "$run" "$out/$name" <<'P' || e=1
import json, os, re, sys
r = json.load(open(sys.argv[1] + "/result.json")); t = r["targets"][0]; n = os.stat(t["image"]).st_size - t["at"]
with open(t["image"], "rb") as f, open(sys.argv[2] + ".img", "wb") as g:
    f.seek(t["at"]); p = 0
    while b := f.read(1 << 20):
        if any(b): g.seek(p); g.write(b)
        p += len(b)
    g.truncate(n // 4096 * 4096)
log = open(sys.argv[1] + "/serial.log", encoding="utf-8", errors="replace").read().replace("\r", "").splitlines(); i = next(i for i, l in enumerate(log) if l.startswith("# format.com")); l = [x for x in log[i:] if not x.startswith("##")]
open(sys.argv[2] + ".log", "w", encoding="utf-8", newline="\n").write("# Windows Server %s, %s\n" % (r["machine"], r["windows"]) + "\n".join(l) + ("\n# the machine was switched off" if r["ended"] == "cut" else "") + "\n")
print(sys.argv[2].rsplit("/", 1)[-1], "version", t["refs"], "ended", r["ended"], r["seconds"], "s", n, "bytes")
P
    rm -f "$run/T0.img"; [ "$end" = first ] && python3 -c "import sys; sys.path.insert(0, sys.argv[1]); import stage; stage.wrap_vhdx.wrap(sys.argv[2], sys.argv[3], 512, signature=b'refs')" "$repo/.claude/skills/corpus-refs/scripts" "$out/$name.img" "$out/../stage/$name.vhdx"
  fi
  [ $e = 0 ] || { echo "$s: FAILED"; tail -n 12 "$run/serial.log" "$t/said" | cut -c1-300; bad=1; }; rm -rf "$t"
done; exit $bad
