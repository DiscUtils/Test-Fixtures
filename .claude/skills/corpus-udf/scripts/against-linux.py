"""The right reader of wrongreaders.py against what Linux showed of the same volume (the view in images/udf): mounted or refused, names, failures,
kinds, sizes, the data's SHA-256, link targets, free blocks, the volume's name, whether it could write. A wrong right reader would make its proofs worthless.

    python against-linux.py RAW...          the volumes where they differ in more or less than catalog/udf/linux-differs.tsv says (image, object, what Linux
                                            has, what the reader has, why, who is right); exit 1 when there is one
    python against-linux.py --all RAW...    every difference, as the first four columns of that table
    python against-linux.py --wrong RAW...  the named wrong readers that differ from Linux in none of these: what they get wrong is a thing Linux
                                            does not show (streams, attributes, folders' parents), or the image proves nothing

RAW is an unpacked image named <slug>.raw. Run it from the root of the repo."""
import hashlib, json, pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import wrongreaders as w                                      # noqa: E402

BIG = 1 << 28                                                 # of a larger file only the size is compared
KIND = {4: "dir", 5: "file", 12: "symlink", 0: "file", 249: "file", 6: "block", 7: "char", 9: "fifo", 10: "socket"}
PLAN = pathlib.Path("catalog/udf/break-plan.tsv")
KNOWN = PLAN.with_name("linux-differs.tsv")


class Sha(w.Right):
    """Right, with the hash of the data in place of the list of blocks"""
    def stored(self, e):
        n, h, at, pos = self.size(e), hashlib.sha256(), 0, 0
        if n > BIG:
            return n, None
        if e["form"] == 3:
            h.update(e["inline"][:n].ljust(n, b"\0"))
            return n, h.hexdigest()
        for t, ln, blk, p in self.runs(e):
            while pos < min(at + ln, n):
                m = min(self.bs, n - pos)
                h.update((self.block(self.physical(blk + (pos - at) // self.bs, p))[:m] if t == 0 else b"").ljust(m, b"\0"))
                pos += m
            at += ln
        h.update(bytes(n - pos))
        return n, h.hexdigest()


def differs(slug, tree):
    """What of the volume Linux showed otherwise: (object, what Linux has, what the reader has)"""
    first, *rest = (json.loads(x) for x in pathlib.Path(f"images/udf/{slug}.view.jsonl").read_text(encoding="utf-8").splitlines())
    volume, refused = first["volume"], first["volume"].get("state") == "refused"
    if isinstance((tree or {}).get(""), str):
        return [("volume", "comes back", "does not come back")]
    if bool(tree) == refused or refused:
        return [("volume", "refuses", "mounts") if refused else ("volume", "mounts", "refuses")] if bool(tree) == refused else []
    theirs, mine, out = {x["path"]: x for x in rest}, {p: x for p, x in tree.items() if p and "(hidden)" not in p}, []
    out += [(p, "there", "not there") if p in theirs else (p, "not there", "there") for p in sorted(set(theirs) ^ set(mine))]
    for p in sorted(set(theirs) & set(mine)):
        a, b = theirs[p], mine[p]
        if (b == "fails") != bool(a.get("errors")):
            out.append((p, ", ".join(f"{k} {v}" for k, v in sorted(a["errors"].items())) if a.get("errors") else "reads", "fails" if b == "fails" else "reads"))
        elif b != "fails":
            if a["type"] in KIND.values() and KIND.get(b["kind"]) != a["type"]:
                out.append((p, a["type"], f"kind {b['kind']}"))
            if a["type"] == "file":
                sha = (a.get("content") or {}).get("sha256")
                out += [(p, f"size {a['size']}", f"size {b['size']}")] * (a["size"] != b["size"]) + [(p, "its data", "other data")] * bool(sha and b["data"] and sha != b["data"])
            if a["type"] == "symlink" and a["target"] is not None and a["target"].encode("utf-8", "surrogateescape") != b.get("target"):
                out.append((p, f"target {a['target']!r}", f"target {b.get('target')!r}"))
    if (volume.get("udf:write_allowed", "yes") == "yes") != (not tree[""]["read-only for"]) and "udf:write_allowed" in volume:
        out.append(("writing", f"allowed {volume['udf:write_allowed']}", f"{tree['']['read-only for'] or 'nothing against it'}"))
    # where the name is not valid, the driver shows InvalidName or what the field holds, and the reader none
    if "label" in volume and (tree[""]["volume"][0] is not None or not tree[""]["volume"][1]) and (volume["label"] or "") != (tree[""]["volume"][0] or ""):
        out.append(("label", repr(volume["label"]), repr(tree[""]["volume"])))
    table = [v[10:] for v in tree[""]["vat"] if isinstance(v, bytes)]   # the name that the table's attribute gives the volume
    if table and "label" in volume and w.tu.dstring(table[0][8:136])[0] != volume["label"]:
        where = "name in the table's header" if not any(table[0][:8]) else "name in the table's attribute"
        out.append((where, repr(volume["label"]), repr(w.tu.dstring(table[0][8:136])[0])))
    free = tree[""]["free"]
    if volume.get("udf:statfs_bfree") not in (None, 0 if free == "fails" else free):
        out.append(("free blocks", str(volume["udf:statfs_bfree"]), str(free)))
    files = volume.get("udf:statfs_files")                     # numFiles and numDirs of the integrity descriptor, and the free blocks
    use = tree[""]["use"] if tree[""]["integrity"] is not None else bytes(8)
    if files is not None and use is not None and free != "fails" and files != (int.from_bytes(use[:4], "little") + int.from_bytes(use[4:8], "little") & 0xFFFFFFFF) + free:
        counts = f"{int.from_bytes(use[:4], 'little')} files, {int.from_bytes(use[4:8], 'little')} folders" if len(use) >= 8 else "counts not known"
        out.append(("number of files", str(files), f"{counts}, {free} free blocks"))
    return out


def main():
    wrong, every, raws, readers = "--wrong" in sys.argv, "--all" in sys.argv, sorted(x for x in sys.argv[1:] if not x.startswith("--")), w.readers()
    known = [tuple(x.split("\t")[:4]) for x in KNOWN.read_text(encoding="utf-8").splitlines()[1:]] if KNOWN.is_file() and not every else []
    rule = {s: k.rpartition("-b")[0] for k, s, *_ in (x.split("\t") for x in PLAN.read_text(encoding="utf-8").splitlines()[1:])}
    tried = found = 0
    for raw in map(pathlib.Path, raws):
        slug = raw.stem
        if not pathlib.Path(f"images/udf/{slug}.view.jsonl").exists():
            continue
        names = sorted({r for k, v in w.named(slug).items() if rule.get(slug, k) == k for r in v}) if wrong else [""]
        for r in names:
            d = differs(slug, w.look(str(raw), type("X", (readers[r], Sha), {}) if r else Sha))
            tried += 1
            if wrong:
                found += not d
                print(slug, r, sep="\t", flush=True) if not d else None
                continue
            mine, table = [(slug, *(str(c).replace("\t", " ").encode("utf-8", "backslashreplace").decode() for c in x)) for x in d], [x for x in known if x[0] == slug]
            lines = [x for x in mine if x not in table] + [(slug, x[1], "in the table", "no longer so") for x in table if x not in mine]
            found += bool(lines)
            for x in lines:
                print(*x, sep="\t", flush=True)
    print(f"{tried} compared, {found} {'as Linux' if wrong else 'differ'}")
    return 1 if found and not wrong else 0


if __name__ == "__main__":
    sys.exit(main())
