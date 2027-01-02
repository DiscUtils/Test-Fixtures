"""Bytes of VMDK files on pages.Image objects, for the edits and the form checks of the designs. Written from the notes of vmdk-spec 5.0; diskread.py does not use it.
An edit function returns the edits that put, fill, cut and retext return, in the order in which they were made; undo() takes one back."""
import hashlib, re, struct
FIELDS = {"magic": (0, 4), "version": (4, 4), "flags": (8, 4), "capacity": (12, 8), "grainSize": (20, 8), "descriptorOffset": (28, 8), "descriptorSize": (36, 8), "numGTEsPerGT": (44, 4),
          "rgdOffset": (48, 8), "gdOffset": (56, 8), "overHead": (64, 8), "uncleanShutdown": (72, 1), "compressAlgorithm": (77, 2)}
AT_END = 0xFFFFFFFFFFFFFFFF


def le(i, at, n): return int.from_bytes(i.get(at, n), "little")
def field(i, name, header=0): at, n = FIELDS[name]; return le(i, header + at, n)
def gd_at(i, k, redundant=False): return field(i, "rgdOffset" if redundant else "gdOffset") * 512 + 4 * k
def gd(i, k, redundant=False): return le(i, gd_at(i, k, redundant), 4)
def gte_at(i, grain, redundant=False): n = field(i, "numGTEsPerGT"); return gd(i, grain // n, redundant) * 512 + 4 * (grain % n)
def gte(i, grain, redundant=False): return le(i, gte_at(i, grain, redundant), 4)
def marker(i, sector): """(value or LBA, size, type) of the marker in a sector"""; return struct.unpack("<QII", i.get(sector * 512, 16))
def packed(i, grain): """the compressed bytes of a stream's grain"""; at = gte(i, grain) * 512; return i.get(at + 12, le(i, at + 8, 4))
def as_marker(value, kind): """a metadata marker's sector"""; return struct.pack("<QII", value, 0, kind).ljust(512, b"\0")


def text_place(i): return (field(i, "descriptorOffset") * 512, field(i, "descriptorSize") * 512) if i.get(0, 4) == b"KDMV" else (0, i.length)
def text(i):
    """the descriptor, embedded or the file itself"""
    return i.get(*text_place(i)).rstrip(b"\0").decode("utf-8")
def key(i, name):
    m = re.search(rf'^{re.escape(name)}\s*=\s*"?([^"\n]*)"?$', text(i), re.M); return m and m[1]


def put(i, structure, name, at, raw, was=None):
    """one edit, as the build record tells it; structure ends with ` of <place>`; `was`: the value that has to stand there before"""
    old, length = i.get(at, len(raw)), i.length; assert old != raw and was in (None, old), (structure, old.hex()); i.put(at, raw)
    return {"structure": structure, "field": name, "offset": at, "size": len(raw), "value": "bytes " + raw.hex(), "was": old.hex(), **({"length": length} if i.length != length else {})}
def set_field(i, place, name, value): at, n = FIELDS[name]; return put(i, f"sparse header of {place}", name, at, value.to_bytes(n, "little"))
def fill(i, structure, name, at, n): return put(i, structure, name, at, bytes(n))
def cut(i, place, length):
    """the file ends at `length`; what was behind it is kept as runs, for undo"""
    n = i.length - length; assert n > 0; tail = [(p * 4096, bytes(b)) for p, b in sorted(i.pages.items()) if (p + 1) * 4096 > length]; runs = [[max(a, length), b[max(length - a, 0):].hex()] for a, b in tail]; i.cut(length)
    return {"structure": f"file end of {place}", "field": "length", "offset": length, "size": n, "value": "truncate", "was": None, "runs": runs, "length": length + n}
def retext(i, place, old, new):
    """`old`, which stands once in the descriptor, becomes `new`; an embedded text keeps its sectors, a descriptor file gets the new length"""
    at, room = text_place(i); t = i.get(at, room).rstrip(b"\0"); a, b = old.encode(), new.encode(); assert t.count(a) == 1, (place, old, t.count(a)); t2 = t.replace(a, b); k = t.index(a)
    if at: assert len(t2) < room, "the text does not fit"; return [put(i, f"descriptor of {place}", "text", at + k, t2[k:].ljust(len(t) - k, b"\0"))]
    out = [put(i, f"descriptor of {place}", "text", k, t2[k:])]; return out + ([cut(i, place, len(t2))] if len(t2) < i.length else [])
def undo(i, e):
    if e["was"] is not None: i.put(e["offset"], bytes.fromhex(e["was"]))
    for at, raw in e.get("runs", ()): i.put(at, bytes.fromhex(raw))
    if "length" in e: i.cut(e["length"]) if i.length > e["length"] else setattr(i, "length", e["length"])
def undo_all(files, edits):
    """the files as they were, {place: Image}; a file that was left out is not made again"""
    out = {p: i.copy() for p, i in files.items()}
    for e in reversed(edits):
        if e["value"] != "left out": undo(out[e["structure"].rpartition(" of ")[2]], e)
    return out


def short(h):
    """hex as the sidecars tell it: whole when short, a run of one byte as `fill`, zeros behind it as such, else the hash"""
    b = bytes.fromhex(h); head = b.rstrip(b"\0")
    if len(b) > 8 and not head: return "fill 00"
    if len(b) <= 16: return h
    if len(head) <= 32: return (head + bytes(-len(head) % 4)).hex() + ", then fill 00"
    return f"{len(b)} bytes with the SHA-256 {hashlib.sha256(b).hexdigest()}"
def tell(e):
    """one edit in words, for the sidecars"""
    what = f"{e['structure']} ({e['field']}), file offset {e['offset']}"
    if e["was"] is None: return f"{what}: {e['value']}" + (f", {e['size']} bytes" if e["size"] else "")
    return f"{what}: {short(e['was']) if len(e['was']) <= 64 else str(e['size']) + ' bytes'} -> {short(e['value'][6:])}"
def u32(v): return struct.pack("<I", v)
def u64(v): return struct.pack("<Q", v)
