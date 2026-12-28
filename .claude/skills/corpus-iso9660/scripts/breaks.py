"""The broken images: one for each rule, an edit of the rule's record on the record's base (records.py); a second only where another part of a reader's
code makes the mistake. The breaks that have no image are in catalog/iso9660/pruned.tsv (make-designs.py tables writes them)."""
import re

import designlib as dl
import records

# rule -> the numbers of its record's breaks that get an image; not named: the first
KEPT = {"DIR-005": [2], "DIR-006": [1], "DIR-018": [0, 1], "ELTORITO-002": [1], "ELTORITO-004": [1], "ELTORITO-005": [2], "ELTORITO-006": [1], "ELTORITO-008": [3], "ENHANCED-001": [4], "ENHANCED-002": [1], "BLOCK-001": [0, 3], "FILE-003": [1, 2, 3], "NAME-003": [0, 3], "SUSP-009": [0, 1], "JNAME-004": [0, 1], "JOLIET-002": [1],
        "PATHTABLE-003": [0, 2], "PATHTABLE-005": [2], "RRATTR-011": [0, 2], "RRNAME-004": [0, 1, 2], "RRATTR-004": [0, 1], "RRATTR-008": [3], "RRNAME-002": [1], "RRRELOC-001": [0, 2],
        "RRRELOC-002": [0, 2], "RRRELOC-003": [1], "SUSP-011": [0, 2], "SUSP-001": [1], "SUSP-004": [1],
        "VD-003": [0, 1], "VD-006": [1], "VD-009": [1], "ZISOFS-001": [1], "ZISOFS-002": [1, 4], "ZISOFS-003": [0, 3], "ZISOFS-004": [0, 2]}
# what another kept break of a rule shows that the first does not
SECOND = {"RRATTR-004": "a record without any system use entry: the mistake is to take the whole disc for damaged, not to miss an attribute",
          "RRATTR-008": "one serial number on two files: the mistake is to take the number for the file's identity, and to give one file's bytes for the other",
          "RRRELOC-001": "a loop through two CL entries: a check of the folders above the CL record does not find it",
          "RRRELOC-002": "location 0, which a reader that keeps the location as a number takes for no CL at all",
          "SUSP-011": "an NM of 4 bytes: the mistake is to take the length minus 5 for the length of the name",
          "RRATTR-011": "a table that names itself: the mistake is to follow tables without counting the depth", "RRNAME-004": "'..' and an empty name: each needs another check than that for '/'",
          "BLOCK-001": "4096, a power of two that a check for 0 or for a power of two lets through", "NAME-003": "a directory named '..': the mistake is to walk or extract above the folder",
          "DIR-018": "the shorter length in the record that leads there: each of the two is right for a reader that uses the other one",
          "JNAME-004": "a ';' where a reader looks for the version, and a backslash that it takes for a separator",
          "PATHTABLE-003": "a cycle: a check of the number's bounds lets it through",
          "ZISOFS-002": "the entry has the wrong size and the header the right one: each of the two is right for a reader that looks at the other alone",
          "ZISOFS-003": "a pointer behind the stored file, to the block of another file; the first is a length below zero",
          "ZISOFS-004": "a block of the right size whose Adler-32 is wrong: the mistake is not to look at it",
          "FILE-003": "the attribute record left out of the bound; and a file inside the claimed volume and behind the end of the image: the mistake is to trust the volume's size",
          "SUSP-009": "a length of 3: a check for 0 lets it through, and the walk goes on inside an entry",
          "VD-003": "the Joliet descriptor instead of the primary one: the mistake is to take a second tree by its type alone"}
# rule, break -> what it breaks more (+) or not (-) than the record says, and why
ALSO = {
    ("DIR-003", 0): ("-NAME-002", "the check stops at a record whose identifier runs past it, and takes no name from it"),
    ("DIR-006", 1): ("+DIR-014", "the rest of the cut record lies behind the last whole one"),
    ("PATHTABLE-003", 0): ("+PATHTABLE-006", "a record of parent 0 stands behind those of parent 1"),
    ("VD-009", 1): ("-PATHTABLE-002", "only the copy's root moved; the first descriptor's tables and tree agree"),
}


# breaks on which xorriso does not end
ENDLESS = {("DIR-008", 0), ("RRRELOC-001", 0), ("RRRELOC-001", 2)}


def kept(rule):
    return KEPT.get(rule, [0])


def images():
    for cid, r in records.load().items():
        if "-INV-" not in cid:
            continue
        rule = cid.replace("ISO9660-INV-", "")
        ks = kept(rule)
        for k in ks:
            route = records.routes(r)[k]
            also = {rule} | {a.replace("ISO9660-INV-", "") for a in route.get("also_breaks") or []}
            for w in ALSO.get((rule, k), ("",))[0].split():
                (also.add if w[0] == "+" else also.discard)(w[1:])
            if rule in ("SESSION-001", "SESSION-002"):
                continue                                       # cases_sessions.py: they need a second session
            fmt, fill = records.base_of(rule, k, route)
            slug = f"iso9660-{cid.replace('ISO9660-', '').lower()}" + (f"-b{k}" if len(ks) > 1 else "")
            im = dl.Image(slug, fmt, purpose=f"{r['rule'].rstrip('.')}: broken", also=also, **({"tool_limit": 15} if (rule, k) in ENDLESS else {}))
            fill(im)
            if re.search(r"Linux[^.]*not[- ]detected", r["notes"]):
                im.accepted.append((f"reader word of {cid}: reads-as-valid", "the record says that Linux does not notice this"))
            if route.get("checksum") == "leave-stale":
                dl.OK.append(("checksum", cid, "the wrong checksum is the break"))
            with im.case(cid, root=True):
                im.ed(*records.edits(rule, k, route))
