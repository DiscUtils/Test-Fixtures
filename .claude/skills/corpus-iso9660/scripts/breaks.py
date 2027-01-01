"""The broken images, one for each broken case: the edit of the case's record on the record's base (records.py), named as the case in lower case. Those of sessions are in
cases_sessions.py, as they need a second session."""
import re

import designlib as dl
import records

# case -> the other cases whose rule its disc breaks too
ALSO = {"ISO9660-GRD-DIR-016": ["ISO9660-GRD-DIR-017"]}
# case -> (what fills the tree, the length the image file is cut to): the edit is of no field
CUT = {"ISO9660-DMG-VD-032": (records.files(A_TXT=6, B_BIN=2097152), 1048576)}
# case -> what is accepted of its disc
ACCEPTED = {"ISO9660-DMG-VD-032": [
    ("content of /B.BIN at 978944", "Linux in the VM returned zeros behind the cut with no error; xorriso, isoinfo and libarchive report the short image (second observation); whether the VM's disk ended at the cut is not settled"),
    ("reader word of ISO9660-DMG-VD-032: reads-as-valid", "the same: Linux in the VM read zeros behind the cut")]}


def images():
    for cid, r in records.load().items():
        if not records.broken(r) or r["area"] == "SESSION":
            continue
        route = records.routes(r)[0]
        fmt, fill = (records.PLAIN, CUT[cid][0]) if cid in CUT else records.base_of(cid, route)
        im = dl.Image(cid.lower(), fmt, purpose=f"{records.rule(r).rstrip('.')}: broken", also={cid, *ALSO.get(cid, ())})
        fill(im)
        if re.search(r"Linux[^.]*not[- ]detected", r.get("notes") or ""):
            im.accepted.append((f"reader word of {cid}: reads-as-valid", "the record says that Linux does not notice this"))
        if route.get("checksum") == "leave-stale":
            dl.OK.append(("checksum", cid, "the wrong checksum is the break"))
        with im.case(cid, root=True):
            if cid in CUT:
                im.host("truncate", "--size", CUT[cid][1], "$IMG")
                im.steps[-1]["cut"] = True
            else:
                im.ed(*records.edits(route))
        im.accepted += ACCEPTED.get(cid, [])
