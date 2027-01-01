"""The mistakes of careless readers on the valid forms of cases_clear.py. See mistakes.py. Imported, not run."""
from mistakes import BLOCK, UNITS, WHOLE, m, of, refusing

LAST = "        px = next(iter(r.every(\"PX\")[-1:]), None)             # each is applied in its turn, as Linux, bsdtar and xorriso do: the last one holds\n"

of("ISO9660-VAL-DIR-024", m("even-length", "rounds the length of a folder record up to an even number", ("            o += r.len\n            if o % SECTOR", "            o += r.len + r.len % 2\n            if o % SECTOR")))
of("ISO9660-VAL-DIR-025", m("sorted-folder", "takes a folder for sorted and stops at a name out of order", ("            self.recs.append(r)\n            if r.fault:", "            if self.recs[2:] and r.id < self.recs[-1].id:\n                break\n            self.recs.append(r)\n            if r.fault:")))
of("ISO9660-VAL-DIR-026", m("steps-over-zeros", "steps over zero bytes between records and reads on", ("                o = (o // SECTOR + 1) * SECTOR\n                continue\n            r = Rec", "                o += 1\n                continue\n            r = Rec")))
of("ISO9660-VAL-DIR-018", refusing("no-length-no-disc", "refuses the disc for a folder of length 0", "any(r.dir and not r.size for f in d.trees[\"plain\"].dirs for r in f.recs)"))
of("ISO9660-VAL-INTERLEAVE-001", m("units-not-known", "reads an interleaved file in one run", (UNITS, "            if True:\n")))
of("ISO9660-VAL-INTERLEAVE-004", m("unit-of-the-first-section", "takes the unit and the gap of the first section for all", (WHOLE, "        for r in n.recs:\n            r = __import__(\"copy\").copy(r)\n            r.fus, r.gap = n.recs[0].fus, n.recs[0].gap\n            at, left = r.ext + r.xar, r.size\n")))
of("ISO9660-VAL-JOLIET-016", m("odd-name-fails", "fails for a Joliet name of an odd length", ("r.id[:len(r.id) & ~1].decode(\"utf-16-be\", \"surrogatepass\")", "(r.id + b\"_\" * (len(r.id) % 2)).decode(\"utf-16-be\", \"surrogatepass\")")))
of("ISO9660-VAL-JOLIET-017", m("joliet-block-size", "takes the block size from the descriptor of the tree", (BLOCK, BLOCK.replace("(d.pvd if kind != \"plain\" else vd)", "vd"))))
of("ISO9660-VAL-RRATTR-028", m("first-attributes", "takes the first PX entry of a record", (LAST, "        px = r.first(\"PX\")\n")))
of("ISO9660-VAL-RRATTR-029", refusing("no-attributes-no-disc", "fails for a file without a PX entry", "d.trees[\"plain\"].rr and any(not r.first(\"PX\") for f in d.trees[\"plain\"].dirs for r in f.recs)"))
of("ISO9660-VAL-RRNAME-012", m("open-name-dropped", "drops a name whose last entry says that more follows", ("            if not e.b[4] & 1:\n                break\n        return out", "            if not e.b[4] & 1:\n                break\n        else:\n            return None\n        return out")))
of("ISO9660-VAL-TIME-008", refusing("impossible-date", "fails for a date that no calendar has", "any(r.date[1] > 12 for f in d.trees[\"plain\"].dirs for r in f.recs)"))
