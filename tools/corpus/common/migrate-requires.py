#!/usr/bin/env python3
"""Migrate `requires` / `excludes` to the token rules of record-format version 2 (section 6, B3, C3).

Usage:
    python tools/corpus/common/migrate-requires.py catalog/<fs>/cases.jsonl [--check] [--env-map FILE] [--rename FILE]

Applies to the case's lists and to every build route's lists:
  - a comma list in an option or mount value becomes one entry per token (commas inside <...> or quotes stay);
  - {"mount": "rw"} is dropped (a plain read-write mount is not a setting);
  - {"case": X} is dropped when X is that route's own field-edit base (the base replaces it; the default route's base also
    clears the case-level entry);
  - an environment key `env:NAME` becomes `<tool>:env` (tool from --env-map, a JSON {NAME: tool}); a bare NAME value becomes
    NAME=<value>; an entry with no value keeps its name (the lint does not check it);
  - --rename: a JSON {old option key: new key, or [new key, new value]} (applied before the rest; a key mapped to null drops the entry).
Prints one line of counts. Rewrites changed lines only.
"""
import argparse
import json
import re
import sys
from collections import Counter


def split_tokens(s):
    out, cur, depth, quote = [], "", 0, None
    for ch in s:
        if quote:
            cur += ch
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
            cur += ch
        elif ch == "<":
            depth += 1
            cur += ch
        elif ch == ">":
            depth = max(0, depth - 1)
            cur += ch
        elif ch == "," and depth == 0:
            out.append(cur.strip())
            cur = ""
        else:
            cur += ch
    out.append(cur.strip())
    return [t for t in out if t]


def fix_list(entries, base, counts, env_map, rename):
    new = []
    for e in entries:
        if not isinstance(e, dict):
            new.append(e)
            continue
        if "case" in e and base and e["case"] == base:
            counts["base-dropped"] += 1
            continue
        if "mount" in e and isinstance(e["mount"], str):
            toks = split_tokens(e["mount"])
            if e["mount"] == "rw":
                counts["rw-dropped"] += 1
                continue
            if len(toks) > 1:
                counts["split"] += 1
            new.extend({"mount": t} for t in toks if t != "rw")
            continue
        if set(e) == {"option", "value"} and isinstance(e["value"], str):
            opt, val = e["option"], e["value"]
            if opt in rename:
                counts["renamed"] += 1
                if rename[opt] is None:
                    continue
                if isinstance(rename[opt], list):
                    opt, val = rename[opt]
                else:
                    opt = rename[opt]
            if opt.startswith("env:"):
                name = opt[4:]
                tool = env_map.get(name)
                if tool:
                    opt = f"{tool}:env"
                    val = f"{name}={val}" if val else name
                    counts["env"] += 1
            if val.startswith("<") or opt.endswith(":env") or val == "":
                new.append({"option": opt, "value": val})
                continue
            toks = split_tokens(val)
            if len(toks) > 1:
                counts["split"] += 1
            new.extend({"option": opt, "value": t} for t in toks)
            continue
        new.append(e)
    return new


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("file")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--env-map")
    ap.add_argument("--rename")
    args = ap.parse_args()
    env_map = json.load(open(args.env_map, encoding="utf-8")) if args.env_map else {}
    rename = json.load(open(args.rename, encoding="utf-8")) if args.rename else {}
    counts, out, changed = Counter(), [], 0
    with open(args.file, encoding="utf-8", newline="") as f:
        lines = f.read().split("\n")
    for line in lines:
        if not line.strip():
            out.append(line)
            continue
        r = json.loads(line)
        before = json.dumps(r, ensure_ascii=False)
        routes = [b for b in (r["build"] if isinstance(r.get("build"), list) else [r.get("build")]) if isinstance(b, dict)]
        default_base = routes[0].get("base") if routes and routes[0].get("by") == "field-edit" else None
        for key in ("requires", "excludes"):
            if isinstance(r.get(key), list):
                r[key] = fix_list(r[key], default_base, counts, env_map, rename)
            for rt in routes:
                if isinstance(rt.get(key), list):
                    b = rt.get("base") if rt.get("by") == "field-edit" else None
                    rt[key] = fix_list(rt[key], b, counts, env_map, rename)
        after = json.dumps(r, ensure_ascii=False)
        if after != before:
            changed += 1
            line = after
        out.append(line)
    if changed and not args.check:
        with open(args.file, "w", encoding="utf-8", newline="") as f:
            f.write("\n".join(out))
    print(f"records-changed={changed}", " ".join(f"{k}={v}" for k, v in counts.items()))
    return 1 if args.check and changed else 0


if __name__ == "__main__":
    sys.exit(main())
