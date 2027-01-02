"""Area CHAIN: parent and child disks."""
from designs import *

# ---- a chain in two folders, with another disk of the parent's name beside the child
base("vmdk-val-chain-005", ("create", "p.vmdk", 64 * M, SPARSE, None), ("write", "p.vmdk", [(0, 128 * K, "/parent"), (32 * M, 64 * K, "/parent")]),
     ("create", "c/x.vmdk", 64 * M, SPARSE, "../p.vmdk"), ("write", "c/x.vmdk", [(64 * K, 64 * K, "/image"), (32 * M, 4 * K, "/image"), (48 * M, 64 * K, "/image")]),
     ("create", "c/p.vmdk", 64 * M, SPARSE, None), ("write", "c/p.vmdk", [(0, 128 * K, "/decoy"), (16 * M, 64 * K, "/decoy")]))
def chain(files):
    x, p, decoy = (files[n] for n in ("c/x.vmdk", "p.vmdk", "c/p.vmdk")); cid = lambda i, k="CID": int(f.key(i, k), 16)
    assert f.key(x, "parentFileNameHint") == "../p.vmdk" and cid(x, "parentCID") == cid(p) != cid(decoy)                               # CHAIN-005
    assert f.gte(x, 0) == 0 != f.gte(p, 0) and f.gte(x, 1) and f.gte(x, 512) and f.gte(decoy, 0)                                       # GRAIN-002
fix("vmdk-val-chain-005", ["VMDK-VAL-CHAIN-005", "VMDK-VAL-GRAIN-002"], {"c/x.vmdk": "image", "p.vmdk": "parent", "c/p.vmdk": "decoy"},
    Disk(64 * M).put(0, 64 * K, "/parent").put(64 * K, 64 * K).put(32 * M, 4 * K).put(32 * M + 4 * K, 60 * K, "/parent").put(48 * M, 64 * K), chain,
    {"VMDK-VAL-CHAIN-005": "file_name_only|file_name_only,no_cid_check", "VMDK-VAL-GRAIN-002": "zero_for_parent"})

# ---- the wrong readers of this area
import posixpath, re
import diskread
T, X, P = 64 * K, "x.vmdk", "p.vmdk"
def links(files, *places):
    """each link names the next one and holds its CID; the last one is a base"""
    for c, p in zip(places, places[1:]): assert f.key(files[c], "parentCID") == f.key(files[p], "CID") and f.key(files[c], "parentFileNameHint") == posixpath.relpath(p, posixpath.dirname(c) or "."), (c, p)
    assert f.key(files[places[-1]], "parentCID") == "ffffffff" and "parentFileNameHint" not in f.text(files[places[-1]])
class EightDigits:
    def number(self, key):
        if len(self.keys[key]) != 8: raise diskread.Refused(f"{key} has not eight digits")
        return super().number(key)
class WithLineEnd:
    """takes eight characters behind the `=`, whatever they are"""
    def number(self, key): t = re.search(rf"(?im)^{key}=", raw := self.text()); v = raw[t.end():t.end() + 8]; return int(v, 16) if re.fullmatch("[0-9a-fA-F]{8}", v) else v
class FromTop:
    """every hint from the folder of the disk that was opened"""
    def find_parent(self, want): self.folder = posixpath.dirname((*self.seen, self.place)[0]); return super().find_parent(want)
def hint_cut(at):
    class Cut:
        def parse(self, text): keys, lines = super().parse(text); k = "parentfilenamehint"; return ({**keys, k: keys[k].split(at)[0]} if k in keys else keys), lines
    return Cut
class OneParent:
    """an absent grain of the parent is zeros: nobody asks the parent's parent"""
    def under(self, at, n): return [("zero", n)] if self.seen else super().under(at, n)
class OldestWins:
    """what an older link holds stands before what a newer one wrote"""
    def read(self, at, n):
        if self.parent is None: return super().read(at, n)
        out = []
        while n:
            k = min(n, T - at % T); old = self.parent.read(at, k); out += old if any(w == "data" and b.count(0) < len(b) for w, b in old) else super().read(at, k); at += k; n -= k
        return diskread.join(out)
class SparseParents:
    def find_parent(self, want):
        p = super().find_parent(want)
        if "flat" in p.keys["createtype"].lower(): raise diskread.Refused("a parent of a kind that it does not take")
        return p
class NoFlatParent:
    def find_parent(self, want): p = super().find_parent(want); return None if "flat" in p.keys["createtype"].lower() else p
class NoNul:
    def text(self):
        if b"\0" in self.f.get(0, self.f.length): raise diskread.Refused("NUL in a text file")
        return super().text()
class NulLine:
    def text(self): return self.f.get(0, self.f.length).decode()
    def parse(self, text):
        for l in text.splitlines():
            if l.strip() and l[0] != "#" and "=" not in l and not l.startswith("RW "): raise diskread.Refused(f"a line that it does not know: {l[:4]!r}")
        return super().parse(text)
class MissingIsZero:
    def find_parent(self, want): p = super().find_parent(want); return None if isinstance(p, diskread.Lost) and "missing" in p.why else p
class NoMemory:
    def loop(self): pass
class DepthLimit:
    """does not remember the links either, and ends the chain with zeros at the 32nd"""
    def loop(self): pass
    def find_parent(self, want): return None if len(self.seen) >= 32 else super().find_parent(want)
class LoopIsLost:
    """opens the chain and ends it, with errors, where it comes back to a link"""
    def find_parent(self, want): return diskread.Lost("a loop") if diskread.file_at(self.files, self.folder, self.keys["parentfilenamehint"]) in (*self.seen, self.place) else super().find_parent(want)
for name, kind in {"eight_digits": EightDigits, "cid_with_line_end": WithLineEnd, "hints_from_top": FromTop, "hint_cut_at_hash": hint_cut("#"), "hint_cut_at_equals": hint_cut("="), "hint_cut_at_blank": hint_cut(" "), "one_parent": OneParent,
                   "oldest_wins": OldestWins, "sparse_parents_only": SparseParents, "no_flat_parent": NoFlatParent, "no_nul": NoNul, "nul_is_a_line": NulLine, "missing_parent_is_zero": MissingIsZero, "no_memory": NoMemory, "depth_limit": DepthLimit, "loop_is_lost": LoopIsLost}.items(): reader_mistake("chain_" + name, Disk=kind)

# ---- three links in one folder, and short CIDs, as qemu's %x leaves a value below 10000000
base("vmdk-val-chain", ("create", P, 64 * M, SPARSE, None), ("write", P, [(0, 4 * T, "/parent"), (48 * M, T, "/parent")]), ("create", "m.vmdk", 64 * M, SPARSE, P), ("write", "m.vmdk", [(T, 2 * T, "/middle")]),
     ("create", X, 64 * M, SPARSE, "m.vmdk"), ("write", X, [(2 * T, T, "/image")]))
SHORT = {P: "1a2b3c", "m.vmdk": "5e6f7", X: "4d5e"}
def short_cids(files):
    out = []; old = {p: f.key(i, "CID") for p, i in files.items()}
    for p, i in files.items():
        out += f.retext(i, p, f"\nCID={old[p]}\n", f"\nCID={SHORT[p]}\n")
        if (up := {X: "m.vmdk", "m.vmdk": P}.get(p)): out += f.retext(i, p, f"\nparentCID={old[up]}\n", f"\nparentCID={SHORT[up]}\n")
    return out
def three_links(files):
    links(files, X, "m.vmdk", P); assert all(f"\nCID={c}\n" in f.text(files[p]) for p, c in SHORT.items())                                              # CHAIN-002
    assert [[bool(f.gte(files[p], g)) for g in range(5)] for p in (P, "m.vmdk", X)] == [[1, 1, 1, 1, 0], [0, 1, 1, 0, 0], [0, 0, 1, 0, 0]]              # CHAIN-011
fix("vmdk-val-chain", ["VMDK-VAL-CHAIN-002", "VMDK-VAL-CHAIN-011"], {X: "image", "m.vmdk": "parent", P: "parent"}, Disk(64 * M).put(0, T, "/parent").put(T, T, "/middle").put(2 * T, T).put(3 * T, T, "/parent").put(48 * M, T, "/parent"),
    three_links, {"VMDK-VAL-CHAIN-002": "chain_eight_digits|chain_cid_with_line_end", "VMDK-VAL-CHAIN-011": "chain_one_parent|chain_oldest_wins"}, edit=short_cids)

# ---- three links in three folders
B, A = "a/b/x.vmdk", "a/m.vmdk"
base("vmdk-val-chain-006", ("create", P, 64 * M, SPARSE, None), ("write", P, [(0, T, "/parent")]), ("create", A, 64 * M, SPARSE, "../p.vmdk"), ("write", A, [(T, T, "/middle")]),
     ("create", B, 64 * M, SPARSE, "../m.vmdk"), ("write", B, [(2 * T, T, "/image")]))
fix("vmdk-val-chain-006", ["VMDK-VAL-CHAIN-006"], {B: "image", A: "parent", P: "parent"}, Disk(64 * M).put(0, T, "/parent").put(T, T, "/middle").put(2 * T, T), lambda files: links(files, B, A, P),
    {"VMDK-VAL-CHAIN-006": "chain_hints_from_top"})

# ---- two links: x over a parent
def two(at=T): return Disk(64 * M).put(0, T, "/parent").put(at, T)
def pair(name, parent=P, options=SPARSE, first=((0, T, "/parent"),), then=()):
    base(name, ("create", parent, 64 * M, options, None), ("write", parent, list(first)), ("create", X, 64 * M, SPARSE, parent), ("write", X, [(T, T, "/image")]), *then)
ODD = "p a=1#.vmdk"
pair("vmdk-val-chain-008", ODD)
def odd(files): links(files, X, ODD); assert 'parentFileNameHint="p a=1#.vmdk"\n' in f.text(files[X])
fix("vmdk-val-chain-008", ["VMDK-VAL-CHAIN-008"], {X: "image", ODD: "parent"}, two(), odd, {"VMDK-VAL-CHAIN-008": "chain_hint_cut_at_hash|chain_hint_cut_at_equals|chain_hint_cut_at_blank"})

pair("vmdk-val-chain-013", options="subformat=monolithicFlat", first=[(0, 2 * T, "/parent")])
def over_flat(files): links(files, X, P); assert f.key(files[P], "createType") == "monolithicFlat" and 'RW 131072 FLAT "p-flat.vmdk" 0\n' in f.text(files[P]) and files["p-flat.vmdk"].length == 64 * M
fix("vmdk-val-chain-013", ["VMDK-VAL-CHAIN-013"], {X: "image", P: "parent", "p-flat.vmdk": "extent"}, two(), over_flat, {"VMDK-VAL-CHAIN-013": "chain_sparse_parents_only|chain_no_flat_parent"})

# ---- one extent of 3 GiB over two that meet at 2 GiB
S1, S2 = "p-s001.vmdk", "p-s002.vmdk"
base("vmdk-val-chain-012", ("create", P, 3 * G, "subformat=twoGbMaxExtentSparse", None), ("write", P, [(at, T, "/parent") for at in (0, 2 * G - T, 2 * G, 2 * G + M)]), ("create", X, 3 * G, SPARSE, P),
     ("write", X, [(T, T, "/image"), (2 * G + T, T, "/image")]))
def split(files): links(files, X, P); assert f'RW 4194304 SPARSE "{S1}"\nRW 2097152 SPARSE "{S2}"\n' in f.text(files[P]) and 'RW 6291456 SPARSE "x.vmdk"\n' in f.text(files[X])
fix("vmdk-val-chain-012", ["VMDK-VAL-CHAIN-012"], {X: "image", P: "parent", S1: "extent", S2: "extent"},
    Disk(3 * G).put(0, T, "/parent").put(T, T).put(2 * G - T, T, "/parent").put(2 * G, T, "/parent").put(2 * G + T, T).put(2 * G + M, T, "/parent"), split, {"VMDK-VAL-CHAIN-012": "first_extent_only"})

# ---- a chain that is broken: only the child's own grain is sure
def own(): return Disk(64 * M).err(0, 64 * M).put(T, T)
pair("vmdk-dmg-chain-003", first=[(0, T, "/parent"), (3 * T, T, "/parent")], then=[("write", P, [(0, T, "/changed")])])
def changed(files): x, p = files[X], files[P]; assert f.key(x, "parentFileNameHint") == P and f.key(x, "parentCID") != f.key(p, "CID") and f.gte(x, 0) == 0 != f.gte(x, 1) and f.gte(p, 0) and f.gte(p, 3)
fix("vmdk-dmg-chain-003", ["VMDK-DMG-CHAIN-003"], {X: "image", P: "parent"}, own(), changed, {"VMDK-DMG-CHAIN-003": "no_cid_check"}, refuses=True,
    say={"still_reads": "the grain that x holds at 64 KiB, and p opened by itself, with its new content at 0"})
pair("vmdk-dmg-chain-009")
def alone(files): x = files[X]; assert list(files) == [X] and f.key(x, "parentFileNameHint") == P and f.key(x, "parentCID") != "ffffffff" and f.gte(x, 0) == 0 != f.gte(x, 1)
fix("vmdk-dmg-chain-009", ["VMDK-DMG-CHAIN-009"], {X: "image"}, own(), alone, {"VMDK-DMG-CHAIN-009": "chain_missing_parent_is_zero"}, refuses=True, gone={P: "parent"}, before=two())

# ---- a parent named by its full path, which is true while the writer runs
HOLDER, AT = full_holder("base/parent.vmdk"); DEEP = HOLDER.removeprefix("/srv/")
base("vmdk-val-chain-007", ("create", DEEP, 64 * M, SPARSE, None), ("write", DEEP, [(0, 2 * T, "/parent"), (48 * M, T, "/parent")]), ("create", "child/disk.vmdk", 64 * M, SPARSE, HOLDER), ("write", "child/disk.vmdk", [(T, T, "/image")]), ("move", AT, DEEP))
def by_full_path(files): x, p = files["child/disk.vmdk"], files[AT]; assert f.key(x, "parentFileNameHint") == HOLDER and len(HOLDER) == 200 and f.key(x, "parentCID") == f.key(p, "CID") and f.gte(x, 0) == 0 != f.gte(x, 1)
class Joined:
    """puts the child's folder before every hint"""
    def find_parent(self, want): self.keys["parentfilenamehint"] = self.keys["parentfilenamehint"].lstrip("/"); return super().find_parent(want)
reader_mistake("chain_joins_full_path", Disk=Joined)
fix("vmdk-val-chain-007", ["VMDK-VAL-CHAIN-007"], {"child/disk.vmdk": "image", AT: "parent"}, Disk(64 * M).put(0, T, "/parent").put(T, T).put(48 * M, T, "/parent"), by_full_path,
    {"VMDK-VAL-CHAIN-007": "chain_joins_full_path|file_name_only"}, full=(HOLDER, AT))

# ---- a loop of two links
def whole_text(name, cid, parent, hint):
    return (f'# Disk DescriptorFile\nversion=1\nCID={cid}\nparentCID={parent}\ncreateType="monolithicSparse"\nparentFileNameHint="{hint}"\n\n# Extent description\nRW 131072 SPARSE "{name}"\n\n# The Disk Data Base\n#DDB\n\n'
            'ddb.virtualHWVersion = "4"\nddb.geometry.cylinders = "130"\nddb.geometry.heads = "16"\nddb.geometry.sectors = "63"\nddb.adapterType = "ide"\nddb.toolsVersion = "2147483647"\n')
LOOP = {P: whole_text(P, "11111111", "22222222", X), X: whole_text(X, "22222222", "11111111", P)}
pair("vmdk-grd-chain-010")
def tie(files): return [f.put(files[p], f"descriptor of {p}", "the whole text", f.text_place(files[p])[0], t.encode().ljust(f.text_place(files[p])[1], b"\0")) for p, t in LOOP.items()]
def tied(files): assert all(f.text(files[p]) == t for p, t in LOOP.items()) and not any(f.gte(i, 2) for i in files.values())
fix("vmdk-grd-chain-010", ["VMDK-GRD-CHAIN-010"], {X: "image", P: "parent"}, Disk(64 * M).err(0, 64 * M).put(0, T, "/parent").put(T, T), tied, {"VMDK-GRD-CHAIN-010": "chain_no_memory|chain_depth_limit"}, edit=tie, before=two(), refuses=True,
    lenient_by={"VMDK-GRD-CHAIN-010": "chain_loop_is_lost"},
    say={"edit": "the embedded descriptor of each file is written anew: p.vmdk has CID=11111111, parentCID=22222222 and parentFileNameHint=\"x.vmdk\"; x.vmdk has CID=22222222, parentCID=11111111 and parentFileNameHint=\"p.vmdk\""})

# ---- NUL behind the text of a descriptor file, which qemu leaves at its first write
base("vmdk-dmg-chain-004", ("create", "disk.vmdk", 64 * M, "subformat=monolithicFlat", None), ("write", "disk.vmdk", [(0, T, "/image")]))
def nul_end(files):
    i = files["disk.vmdk"]; b = i.get(0, i.length); t = b.rstrip(b"\0"); assert i.length == 512 > len(t) and b"\0" not in t and t.endswith(b'ddb.toolsVersion = "2147483647"\n') and files["disk-flat.vmdk"].length == 64 * M
fix("vmdk-dmg-chain-004", ["VMDK-DMG-CHAIN-004"], {"disk.vmdk": "image", "disk-flat.vmdk": "extent"}, Disk(64 * M).put(0, T), nul_end, {"VMDK-DMG-CHAIN-004": "chain_no_nul|chain_nul_is_a_line"})
