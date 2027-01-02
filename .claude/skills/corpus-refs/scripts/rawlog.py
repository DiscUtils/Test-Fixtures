"""Lists the log records of a ReFS 3.x volume: rawlog.py VOLUME.img  (finds 4 KiB blocks that start with MLog)"""
import json, os, struct, sys
def scan(path):
    f = open(path, "rb"); out = []
    def part(o, n): f.seek(o); return f.read(n)
    def places():
        o, size = 0, f.seek(0, 2)
        while o < size:                     # in pieces: a large image does not fit into the address space that a tally may use
            if hasattr(os, "SEEK_DATA"):
                try: o = os.lseek(f.fileno(), o, os.SEEK_DATA) >> 24 << 24
                except OSError: return
            b = part(o, 1 << 24); q = b.find(b"MLog")
            while q >= 0:
                if q % 4096 == 0: yield o + q
                q = b.find(b"MLog", q + 4)
            o += 1 << 24
    for p in places():
            r = part(p, 4096); lsn, prev, n = struct.unpack_from("<QQI", r, 0x28); e = struct.unpack_from("<I", r, 0x54)[0]
            if e == 0x78:
                pl, po, ty = struct.unpack_from("<I", r, 0x98)[0], struct.unpack_from("<I", r, 0xA0)[0], struct.unpack_from("<Q", r, 0xA8)[0]; blocks, ops = [], []; q = 0x78 + po; left = pl; big = part(p, 4096 * max(n, 1))
                while ty == 2 and left >= 8:
                    t, h = struct.unpack_from("<II", big, q)
                    if not t or t > left: break
                    k = q + h; b = t; rs = []; oo = []
                    while b >= 0x38:
                        s, op = struct.unpack_from("<II", big, k)
                        if not s or s > b: break
                        rs.append((op, struct.unpack_from("<I", big, k + 0x2C)[0])); oo.append((op, *struct.unpack_from("<8xI4xI", big, k)[:2])); k += s; b -= s
                    blocks.append(rs); ops.append(oo); q += h + t; left -= h + t
                out.append(dict(at=p, lsn=lsn, prev=prev, blocks4k=n, type=ty, open=struct.unpack_from("<I", r, 0x20)[0], tx=blocks, ops=ops, mark=bytes(r[4:8])))
    return out
if __name__ == "__main__":
    l = scan(sys.argv[1]); d = [x for x in l if x["type"] == 2]; print(len(l), "records, data", len(d), "control at", [(hex(x["at"]), hex(x["lsn"])) for x in l if x["type"] == 1])
    for x in sorted(d, key=lambda x: x["lsn"])[-int(sys.argv[2]) if len(sys.argv) > 2 else -12:]: print(hex(x["at"]), "lsn", hex(x["lsn"]), "prev", hex(x["prev"]), "4K", x["blocks4k"], "open", x["open"], "blocks", len(x["tx"]), "start/commit", ["%d%d" % (bool(b and b[0][1] & 1), bool(b and b[-1][1] & 2)) for b in x["tx"]][:10])
    part = [x for x in d if any(b and (not b[0][1] & 1 or not b[-1][1] & 2) for b in x["tx"])]; print("records with a part of a transaction:", len(part), "most blocks", max((len(x["tx"]) for x in d), default=0))
