#!/usr/bin/env python3
# Host side of read.sh: python3 -I compose.py READER JOBDIR OUTDIR QEMU_STATUS SECONDS. The job files were written by a
# guest that ran untrusted code: only regular files are read, as data.
import json, os, stat, sys

reader, job, out, qrc, wall = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), float(sys.argv[5])


def read(name, limit=256 << 20):
    try:
        fd = os.open(os.path.join(job, name), os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError:
        return ""
    with os.fdopen(fd, "rb") as f:
        return f.read(limit).decode("utf-8", "replace") if stat.S_ISREG(os.fstat(fd).st_mode) else ""


def loads(s):
    try:
        return json.loads(s)
    except ValueError:
        return None


meta = loads(read("meta.json")) or {}
entries = {}
for name in ["parts.jsonl"] + sorted(n for n in os.listdir(job) if n.startswith("parts-") and n.endswith(".jsonl")):
  for line in read(name).split("\n"):
    r = loads(line)
    if isinstance(r, dict) and "i" in r and isinstance(r.get("e"), dict):
        entries[r["i"]] = r["e"]
rc = read("rc").strip()
console, dmesg, runlog = read("console.log"), read("dmesg.log"), read("run.log")
kernel = console + dmesg
oops = [l for l in kernel.splitlines() if any(k in l for k in ("BUG:", "Oops", "Kernel panic", "general protection fault"))]
warn = [l for l in dmesg.splitlines() if "WARNING: " in l]
ended = "normal"
if qrc == 137 or rc == "137":
    ended = "timeout"
if oops or meta.get("crashed") or (rc and rc not in ("0", "137")) or (not rc and qrc != 137):
    ended = "crash"
message = meta.get("message")
for label, lines in (("kernel", oops), ("kernel warning", warn)):
    if lines:
        message = ((message + " | ") if message else "") + label + ": " + lines[0].strip()[-200:]
if not meta:
    message = "the guest wrote no result (status %d)" % qrc
head = {"reader": reader, "version": meta.get("version"), "opened": bool(meta.get("opened")), "message": message,
        "seconds": meta.get("seconds") if meta.get("done") else round(wall, 1)}
for k in ("rss_mb", "label"):
    if k in meta:
        head[k] = meta[k]
head["ended"] = ended
if ended != "normal" and not meta.get("complete"):
    for e in entries.values():
        if e.get("type") == "file" and "sha256" not in e and "error" not in e:
            e["error"] = "not read: the run ended with a %s" % ended
with open(os.path.join(out, reader + ".jsonl"), "w", encoding="ascii", newline="\n") as f:
    f.write(json.dumps(head) + "\n")
    for i in sorted(entries, key=lambda i: str(entries[i].get("path"))):
        f.write(json.dumps(entries[i], ensure_ascii=True) + "\n")
with open(os.path.join(out, reader + ".log"), "w", encoding="utf-8", errors="replace", newline="\n") as f:
    f.write("== run\n" + runlog[-200000:] + "\n== console\n" + console[-50000:] + "\n== dmesg (refs, faults)\n" +
            "\n".join(l for l in dmesg.splitlines() if "refs" in l.lower() or "BUG" in l or "Oops" in l)[-20000:] + "\n")
errors = sum(1 for e in entries.values() if "error" in e or any("error" in s for k in ("streams", "snapshots") for s in e.get(k, {}).values()))
print("%-11s opened=%s names=%d with_errors=%d ended=%s seconds=%s%s" % (reader, head["opened"], len(entries), errors, ended,
      head["seconds"], "  message: " + message[:300] if message else ""))
