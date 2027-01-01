"""Bytes of VHD and VHDX files on pages.Image objects: checksums, tables, items, locators, log entries. Written from vhd-spec 1.0 and MS-VHDX."""
import struct, uuid
K, M, G, T = 1 << 10, 1 << 20, 1 << 30, 1 << 40

# ---- VHD (big-endian)
def vhdsum(x, field):
    y = bytearray(x); y[field:field + 4] = bytes(4); return ~sum(y) & 0xFFFFFFFF
def be(i, at, n): return int.from_bytes(i.get(at, n), "big")
def putbe(i, at, n, v): i.put(at, v.to_bytes(n, "big"))
def end(i): return i.length - 512
def fix_footer(i, at): putbe(i, at + 64, 4, vhdsum(i.get(at, 512), 64))
def head(i): return be(i, 16, 8)
def fix_head(i): h = head(i); putbe(i, h + 36, 4, vhdsum(i.get(h, 1024), 36))
def table(i): return be(i, head(i) + 16, 8)
def footer(i, off, n, v, where="both"):
    for at in {"both": (0, end(i)), "end": (end(i),), "copy": (0,)}[where]: putbe(i, at + off, n, v); fix_footer(i, at)
def geometry(sectors):
    if sectors > 65535 * 16 * 255: sectors = 65535 * 16 * 255
    if sectors >= 65535 * 16 * 63: s, h, ct = 255, 16, sectors // 255
    else:
        s = 17; ct = sectors // 17; h = max(4, (ct + 1023) // 1024)
        if ct >= h * 1024 or h > 16: s, h = 31, 16; ct = sectors // 31
        if ct >= h * 1024: s, h = 63, 16; ct = sectors // 63
    return struct.pack(">HBB", ct // h, h, s)
def fixed_footer(size, seed, creator=b"vpc "):
    b = bytearray(512); b[:8] = b"conectix"; struct.pack_into(">IIQI", b, 8, 2, 0x10000, 0xFFFFFFFFFFFFFFFF, 0)
    b[28:32] = creator; struct.pack_into(">I4sQQ", b, 32, 0x50003, b"Wi2k", size, size); b[56:60] = geometry(size // 512); struct.pack_into(">I", b, 60, 2)
    b[68:84] = uuid.uuid5(uuid.NAMESPACE_URL, seed).bytes; struct.pack_into(">I", b, 64, vhdsum(b, 64)); return bytes(b)
def slots(i): h = head(i); return [i.get(h + 576 + 24 * k, 24) for k in range(8)]
def slot(i, k, raw): i.put(head(i) + 576 + 24 * k, raw); fix_head(i)

# ---- VHDX (little-endian)
CRC = []
for n in range(256):
    c = n
    for _ in range(8): c = c >> 1 ^ 0x82F63B78 if c & 1 else c >> 1
    CRC.append(c)
def crc32c(x):
    c = 0xFFFFFFFF
    for v in x: c = CRC[(c ^ v) & 255] ^ c >> 8
    return c ^ 0xFFFFFFFF
def summed(x): y = bytearray(x); y[4:8] = bytes(4); y[4:8] = struct.pack("<I", crc32c(y)); return bytes(y)
def le(i, at, n): return int.from_bytes(i.get(at, n), "little")
def putle(i, at, n, v): i.put(at, v.to_bytes(n, "little"))
HEADERS, TABLES = (64 * K, 128 * K), (192 * K, 256 * K)
BAT, META = uuid.UUID("2DC27766-F623-4200-9D64-115E9BFD4A08"), uuid.UUID("8B7CA206-4790-4B9A-B8FE-575F050F886E")
PARAMS, SIZE, PAGE83, LOGICAL, PHYSICAL, LOCATOR = (uuid.UUID(x) for x in ("CAA16737-FA36-4D43-B3B6-33F0AA44E76B", "2FA54224-CD1B-4876-B211-5DBED83BF4B8", "BECA12AB-B2E6-4523-93EF-C309E000C746",
    "8141BF1D-A96F-4709-BA47-F233A8FAAB5F", "CDA348C7-445D-4471-9CC9-E9885251C556", "A8D35F2D-B30B-454D-ABF7-D3D84834AB0C"))
LOCATOR_TYPE = uuid.UUID("B04AEFB7-D19E-4A81-B789-25B8E9445913")

def fix_header(i, at): i.put(at, summed(i.get(at, 4096)))
def fix_table(i, at): i.put(at, summed(i.get(at, 64 * K)))
def current(i):
    """the file offset of the current header: right checksum, larger sequence number"""
    good = [(le(i, h + 8, 8), h) for h in HEADERS if i.get(h, 4) == b"head" and summed(i.get(h, 4096)) == i.get(h, 4096)]
    return max(good)[1]
def header(i, off, raw, where=HEADERS):
    for h in where: i.put(h + off, raw); fix_header(i, h)
def regions(i): return [[uuid.UUID(bytes_le=i.get(e, 16)), le(i, e + 16, 8), le(i, e + 24, 4), le(i, e + 28, 4)] for e in (192 * K + 16 + 32 * k for k in range(le(i, 192 * K + 8, 4)))]
def set_regions(i, rs):
    for t in TABLES:
        i.fill(t + 16, 32 * max(len(rs), le(i, t + 8, 4))); putle(i, t + 8, 4, len(rs))
        for k, (g, at, n, need) in enumerate(rs): i.put(t + 16 + 32 * k, g.bytes_le + struct.pack("<QII", at, n, need))
        fix_table(i, t)
def region(i, g): return next(r[1] for r in regions(i) if r[0] == g)
def bat(i): return region(i, BAT)
def entry(i, k): return le(i, bat(i) + 8 * k, 8)
def set_entry(i, k, v): putle(i, bat(i) + 8 * k, 8, v)
def items(i):
    m = region(i, META); return [i.get(m + 32 + 32 * k, 32) for k in range(le(i, m + 10, 2))]
def set_items(i, es):
    m = region(i, META); i.fill(m + 32, 32 * max(len(es), le(i, m + 10, 2))); i.put(m + 32, b"".join(es)); putle(i, m + 10, 2, len(es))
def item(g, off, n, flags): return g.bytes_le + struct.pack("<IIII", off, n, flags, 0)
def item_at(i, g): e = next(e for e in items(i) if e[:16] == g.bytes_le); return region(i, META) + struct.unpack_from("<I", e, 16)[0], struct.unpack_from("<I", e, 20)[0]
def locator(i):
    at, n = item_at(i, LOCATOR); v = i.get(at, n)
    return [(v[a:a + kl].decode("utf-16-le"), v[b:b + vl].decode("utf-16-le")) for a, b, kl, vl in (struct.unpack_from("<IIHH", v, 20 + 12 * k) for k in range(struct.unpack_from("<H", v, 18)[0]))]
def build_locator(pairs, kind=LOCATOR_TYPE, order=None, gap=0):
    """order: in which order the strings lie in the item (0, 1 = key and value of the first pair, 2, 3 ...); gap: zero bytes between them"""
    texts = [s.encode("utf-16-le") for p in pairs for s in p]; at = {}; body = b""; start = 20 + 12 * len(pairs)
    for k in order or range(len(texts)): at[k] = start + len(body); body += texts[k] + bytes(gap)
    return kind.bytes_le + struct.pack("<HH", 0, len(pairs)) + b"".join(struct.pack("<IIHH", at[2 * k], at[2 * k + 1], len(texts[2 * k]), len(texts[2 * k + 1])) for k in range(len(pairs))) + body
def put_locator(i, raw):
    at, n = item_at(i, LOCATOR); m = region(i, META); i.fill(at, n); i.put(at, raw)
    set_items(i, [e[:20] + struct.pack("<I", len(raw)) + e[24:] if e[:16] == LOCATOR.bytes_le else e for e in items(i)])

# ---- the log
def log_place(i): h = current(i); return le(i, h + 72, 8), le(i, h + 68, 4)
def log_entry(seq, tail, guid, flushed, last, updates):
    """updates: (file offset, 4096 bytes) or (file offset, length) for zeros"""
    n = len(updates); first = (64 + 32 * n + 4095) // 4096 * 4096; desc = b""; data = b""
    for at, what in updates:
        if isinstance(what, int): desc += b"zero" + bytes(4) + struct.pack("<QQQ", what, at, seq)
        else:
            assert len(what) == 4096 and at % 4096 == 0
            desc += b"desc" + what[4092:] + what[:8] + struct.pack("<QQ", at, seq); data += b"data" + struct.pack("<I", seq >> 32) + what[8:4092] + struct.pack("<I", seq & 0xFFFFFFFF)
    e = b"loge" + bytes(4) + struct.pack("<IIQII16sQQ", first + len(data), tail, seq, n, 0, guid.bytes_le, flushed, last) + desc
    return summed(e.ljust(first, b"\0") + data)
def put_log(i, at, raw):
    """into the ring at log offset `at`, over its end when needed"""
    base, size = log_place(i)
    for o in range(0, len(raw), 4096): i.put(base + (at + o) % size, raw[o:o + 4096])
def entries(i):
    """every whole entry in the ring by its place: (log offset, sequence, tail, guid, flushed, last, length, updates)"""
    base, size = log_place(i); out = []; ring = lambda at, n: b"".join(i.get(base + (at + o) % size, 4096) for o in range(0, n, 4096))
    for at in range(0, size, 4096):
        h = i.get(base + at, 64)
        if h[:4] != b"loge": continue
        n, tail, seq, count, _, g, flushed, last = struct.unpack_from("<IIQII16sQQ", h, 8)
        if n % 4096 or not n or n > size: continue
        raw = ring(at, n)
        if summed(raw) != raw: continue
        up = []; d = (64 + 32 * count + 4095) // 4096 * 4096
        for k in range(count):
            x = raw[64 + 32 * k:96 + 32 * k]; where = struct.unpack_from("<Q", x, 16)[0]
            if x[:4] == b"zero": up.append((where, struct.unpack_from("<Q", x, 8)[0]))
            else: up.append((where, x[8:16] + raw[d + 8:d + 4092] + x[4:8])); d += 4096
        out.append((at, seq, tail, uuid.UUID(bytes_le=g), flushed, last, n, up))
    return out
def active(i):
    """the valid sequence with the header's LogGuid and the highest number: its entries in order, [] for an empty log"""
    g = uuid.UUID(bytes_le=i.get(current(i) + 48, 16)); size = log_place(i)[1]; es = {e[0]: e for e in entries(i) if e[3] == g}
    if g.int == 0: return []
    best = []
    for e in es.values():
        run = [es.get(e[2])]
        while run[-1] and run[-1][0] != e[0] and len(run) < 1 << 12:
            n = es.get((run[-1][0] + run[-1][6]) % size); run.append(n if n and n[1] == run[-1][1] + 1 else None)
        if run[-1] and (not best or e[1] > best[-1][1]): best = run
    return best
def replay(i):
    """the file after its log is applied"""
    run = active(i); r = i.copy()
    for e in run:
        for at, what in e[7]:
            if isinstance(what, int): r.fill(at, what)
            else: r.put(at, what)
    if run: r.length = max(r.length, run[-1][5]); header(r, 48, bytes(16))
    return r
