#!/usr/bin/env python3
"""The words of the images of broken forms: where the break lies, the value there before and after, and what Linux does with it.

Usage (repository root): python .claude/skills/corpus-xfs/scripts/break-text.py [--print] SLUG...
Takes the lines that break-edit.py kept when the image was built (.corpus-work/xfs/edits/<image>.txt, else edit.txt of the try), the observation and the view (of
the finished image, else of the try). Writes the readme's text into .corpus-work/xfs/readmes.json, after the sentences of make-breaks.py; --print only shows it.
Python 3.9+, standard library only."""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
WORK, READMES = ROOT / ".corpus-work" / "xfs", ROOT / ".corpus-work" / "xfs" / "readmes.json"
CALLS = {"lstat": "`lstat`", "readdir": "listing", "read": "reading", "seek": "reading", "open": "opening", "readlink": "`readlink`", "listxattr": "listing the attributes", "getxattr": "reading the attribute"}
WORDS = {"refuses": "refuses the volume", "error-on-access": "mounts, and an access fails", "reads-as-valid": "mounts and reports nothing", "warn-continue": "mounts, warns, and reads on",
         "read-only-only": "mounts it read-only and refuses to write", "crashes": "crashes", "hangs": "does not end"}
VERDICT = {"fix-no-loss": "`xfs_repair` finds it and repairs it without a loss", "fix-discards-data": "`xfs_repair` finds it, and its repair throws data away", "not-detected": "`xfs_repair` does not notice it",
           "no-change": "`xfs_repair` changes nothing", "report-only": "`xfs_repair` reports it and does not repair it", "abort": None}
ITEMS = {4672: "RUI", 4673: "RUD", 4674: "CUI", 4675: "CUD", 4676: "BUI", 4677: "BUD", 4678: "ATTRI", 4679: "ATTRD", 4680: "XMI", 4681: "XMD", 4662: "EFI", 4663: "EFD", 4682: "EFI_RT", 4683: "EFD_RT"}


def hexes(x):
    return x if len(x) <= 32 else f"{x[:16]}...{x[-8:]} ({len(x) // 2} bytes)"


def value(e):
    v = e.get("value")
    return f"`{v[4:]}` (hex)" if isinstance(v, str) and v.startswith("hex:") else "the transaction's number" if v == "TID" else f"the value that was there, {'plus' if v[0] == '+' else 'minus'} {v[1:]}" if isinstance(v, str) and v[:1] in "+-" else f"the value {v}"


def named(item):
    return ("an " if item[0] in "AEIOU" or item[0] == "X" else "a ") + item


def log_edit(e, at):
    """A sentence on an edit of the log: `at` (byte of the image, old, new) of the first place that it changed."""
    at, old, new = at or (None, "", "")
    where = f" (byte {at} of the image)" if at else ""
    if old and new and len(old) == len(new) and {"item", "value", "off"} <= set(e) or old and "rec" in e and "zero" not in e and len(old) == len(new):
        where = f"{where}: `{hexes(new)}`, was `{hexes(old)}`"
        got = lambda n: count(n)  # noqa: E731
    else:
        got = lambda n: f"{count(n)} got {value(e)}"  # noqa: E731
    if "batch" in e:
        return " ".join(log_edit(x, at if k == 0 else None) for k, x in enumerate(e["batch"]))
    if "append" in e:
        kinds = [ITEMS.get(r[1], f"type {r[1]}") for t in e["append"] for r in t[:1] if len(r) > 1]
        return f"A transaction with one {' and one '.join(kinds)} item was added at the end of the log{where}."
    if "db" in e:
        return "Before that, xfs_db: `" + "`, `".join(e["db"]) + "`."
    if "rec" in e:
        rec = {"first": "the first record of the log", "last": "the last record of the log"}.get(e["rec"], f"block {e['rec']} of the log")
        if "zero" in e:
            return f"The {e['zero'] * 512} bytes of {rec} are zero{where}."
        n = e.get("size") or len(e["value"][4:]) // 2
        return f"In {rec}, {'data' if 'data' in e else 'header'} byte {e.get('data', e.get('off'))}, {got(n)}{where}."
    if "item" in e:
        if "resize" in e:
            return f"Region {e['region']} of {named(e['item'])} item of the log was made {e['resize']} bytes long{where}."
        n = e.get("size") or len(e["value"][4:]) // 2
        what = "the operation header of region" if e.get("op") or e.get("hdr") else "region"
        which = f"the {e['item']} item in the middle" if e.get("nth") == "mid" else f"the last {e['item']} item" if e.get("nth") == -1 else f"the first {e['item']} item" if not e.get("nth") and "match" not in e else f"{named(e['item'])} item"
        return f"In {which} of the log, {what} {e['region']}, byte {e['off']}, {got(n)}{where}."
    if "word" in e:
        return f"In the log, the {e['size']} bytes at `{e['word'][:12]}...` got {value(e)}{where}."
    if "at" in e:
        return f"At byte {e['at']} of the image, {count(e['size'])} got {value(e)}."
    raise SystemExit(f"break-text: no words for {json.dumps(e)[:200]}")


STRUCTURES = (("SB ", "Superblock "), ("dir block ", "Folder block "), ("da fsblock ", "The hash or attribute block at filesystem block "), ("fsblock ", "The block at filesystem block "), ("raw fsblock ", "The data at filesystem block "))


def count(n):
    return f"{n} byte" + "s" * (n != 1)


COPIED = {   # what a long piece of new bytes is
    "xfs-grd-symlink-011": "`Z` in each",
    "xfs-dmg-xattr-030": "the block of attributes of `/cases/XFS-INV-ATTR-002/g`, with the place of its own in byte 16",
    "xfs-dmg-xattr-036": "the block with the value of `/cases/XFS-INV-ATTR-013/g`, with the place of its own in byte 40",
    "xfs-dmg-extent-018": "the extents in the first leaf block of `/cases/XFS-INV-BMAP-006/g`",
    "xfs-dmg-dir-051": "the hash tree's root of `/cases/XFS-INV-INV-DIR-022/e`, with the place of its own in byte 16",
    "xfs-dmg-symlink-008": "the block with the target of `/cases/XFS-INV-SYMLINK-001/other`, with the place of its own in byte 40",
}


def records(off, size, header, count):
    """The records of an extent leaf in the `size` bytes from byte `off` of the block, counted from 0; None when no record is there."""
    end = min(off + size, header + 16 * count)
    if off < header or off >= end:
        return None
    first, cut, last = (off - header) // 16, (off - header) % 16, (end - header - 1) // 16
    whole = first + bool(cut)
    rest = "" if whole > last else f"record {whole}" if whole == last else f"records {whole} to {last}"
    return " and ".join(x for x in (f"the end of record {first}" if cut else "", rest) if x)


def zeroed(slug, leaf, fsblock, off, size, old):
    """(name, words) of a piece that is all zeros now; `leaf`: inode's path and record count of the extent leaf that break-edit.py named before it."""
    if leaf and fsblock:
        v4 = "crc=0" in (ROOT / "catalog" / "xfs" / "designs" / f"{slug}.json").read_text(encoding="utf-8")
        what = records(off, size, 24 if v4 else 72, leaf[1])
        if what:
            return f"The leaf of the extent tree of `{leaf[0]}` (filesystem block {fsblock})", f"zeros, was {what}"
    return None, f"zeros, was `{hexes(old)}`"


def places(lines, slug):
    """The sentences of break-edit.py's lines."""
    out, edits, at, leaf = [], [], {}, None
    for x in lines:
        if m := re.match(r"(?:ed\.py \(exit 0\): )?level 0 of inode \d+ (/.*): 1 blocks, numrecs \[(\d+)\]$", x):
            leaf = m[1], int(m[2])
        m = re.match(r"(?:ed\.py \(exit 0\): )?(.*?) \(image byte (\d+)\) (\d+):(\d+) ([0-9a-f]*) -> ([0-9a-f]*)$", x)
        if m:
            name, pos, off, size, old, new = m[1], *map(int, m.groups()[1:4]), m[5], m[6]
            if old != new:
                name = re.sub(r"^inode (\d+) \1$", r"inode \1", name)
                name = re.sub(r"^inode (\d+) (/\S*)$", r"inode \1 (`\2`)", name)
                name = next((b + name[len(a):] for a, b in STRUCTURES if name.startswith(a)), name[:1].upper() + name[1:])
                was = f"`{hexes(new)}`, was `{hexes(old)}`" if size <= 64 else COPIED.get(slug, "")
                if not was and not new.strip("0"):
                    block = re.match(r"The block at filesystem block (\d+)$", name)
                    whose, was = zeroed(slug, leaf, block and block[1], off, size, old)
                    name = whose or name
                if not was:
                    raise SystemExit(f"break-text: {slug}: {size} bytes at {pos + off} need words in COPIED")
                out.append(f"{name}, byte {off} (byte {pos + off} of the image), {count(size)}: {was}.")
        elif x.startswith("edit "):
            edits.append(json.loads(x[5:]))
        elif (m := re.match(r"  byte (\d+):(?: ([0-9a-f]*) -> ([0-9a-f]*)$)?", x)) and edits:
            at.setdefault(len(edits) - 1, (int(m[1]), m[2] or "", m[3] or ""))
    out = out[:6] + ([f"{len(out) - 6} more places of the same kind."] if len(out) > 6 else [])
    return out + [log_edit(e, at.get(k)) for k, e in enumerate(edits) if "ed" not in e]


def kernel(log):
    """The first line of the kernel that says what is wrong, without time and addresses."""
    for part in ("replayed", "read_write", "view", "reader"):
        for x in log.get(part) or []:
            x = re.sub(r"^\[ *[\d.]+\] ", "", x)
            if re.match(r"XFS|attempt to access", x) and not re.search(r"Unmount and run|Mounting V|Ending clean|Starting recovery|Deprecated|EXPERIMENTAL|Quotacheck|First \d+ bytes|io_pages|ra_pages", x):
                return re.sub(r"\+0x[0-9a-f]+/0x[0-9a-f]+|\s+Caller .*", "", re.sub(r"^XFS \([^)]*\): ", "", x)).strip().rstrip(".")
    return None


def result(slug):
    seen = WORK / "observe" / f"{slug}.observation.json"
    seen, view = (seen, ROOT / "images" / "xfs" / f"{slug}.view.jsonl") if seen.is_file() and (ROOT / "images" / "xfs" / f"{slug}.view.jsonl").is_file() else (WORK / "tries" / slug / "observation.json", WORK / "tries" / slug / "view.jsonl")
    obs = json.loads(seen.read_text(encoding="utf-8"))
    word = next(iter(obs["cases"].values()))
    lines = [json.loads(x) for x in view.read_text(encoding="utf-8").splitlines()]
    bad = []
    for x in lines:   # "getxattr:NAME" is the attribute NAME
        calls = {k: v for k, v in (x.get("errors") or {}).items() if k.split(":")[0] in CALLS}
        if calls:
            bad.append((x["path"], list(dict.fromkeys(f"{CALLS[k.split(':')[0]]}{' `' + k.split(':', 1)[1] + '`' if ':' in k else ''}" for k in calls)), next(iter(calls.values()))))
    does = WORDS.get(word["reader"] if isinstance(word["reader"], str) else word["reader"][0], str(word["reader"]))
    design = json.loads((ROOT / "catalog/xfs/designs" / f"{slug}.json").read_text(encoding="utf-8"))
    if word["reader"] == "refuses" and "refuses" not in design and (design.get("damage_after_replay") or {}).get("refused"):   # only the replay fails
        does = "refuses every mount that reads the log; `ro,norecovery` opens the volume as it lies"
    elif word["reader"] == "reads-as-valid" and bad:
        does = "mounts the volume"
    out = f"Linux 7.3 {does}"
    if bad:
        path, calls, no = bad[0]
        out += f": {' and '.join(calls)} of `{path[:60] + ('...' if len(path) > 60 else '')}` fails ({no})" + (f", as do {len(bad) - 1} more objects" if len(bad) > 1 else "")
    said = kernel(obs.get("kernel_log") or {})
    out += f". The kernel says: `{said[:200]}`." if said else "."
    fix = VERDICT.get(word.get("checker"), "")
    return out + (f" {fix}." if fix else "")


def text(slug):
    kept = WORK / "edits" / f"{slug}-img0.dd.txt"
    kept = kept if kept.is_file() else WORK / "tries" / slug / "edit.txt"
    return "The break: " + " ".join(places(kept.read_text(encoding="utf-8").splitlines(), slug)) + "\n\n" + result(slug)


def main():
    slugs = [a for a in sys.argv[1:] if not a.startswith("-")]
    if not slugs:
        print(__doc__)
        return 2
    readmes = json.loads(READMES.read_text(encoding="utf-8")) if READMES.is_file() else {}
    for s in slugs:
        t = text(s)
        if "--print" in sys.argv:
            print(f"== {s}\n{t}")
            continue
        first, *rest = [x for x in readmes.get(s, "").split("\n\n") if not x.startswith(("The break: ", "Linux 7.3 "))]   # its own of an earlier run
        rest = "\n\n".join(rest)
        if "`ro,norecovery`" in rest:
            t = t.replace("; `ro,norecovery` opens the volume as it lies", "")
        readmes[s] = "\n\n".join(x for x in (first, t, rest) if x)
    if "--print" not in sys.argv:
        READMES.write_text(json.dumps(readmes, indent=1, ensure_ascii=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
