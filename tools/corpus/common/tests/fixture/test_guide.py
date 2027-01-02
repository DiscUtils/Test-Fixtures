#!/usr/bin/env python3
"""Runs the code of docs/using-the-sets.md as it stands on the page: each listing against itself, against wrong readings and against
expect.judge, which has to decide the same.
Run: python tools/corpus/common/tests/fixture/test_guide.py                      a small made-up set (exit 1 on a failed expectation)
     python .../test_guide.py --set FOLDER [SIDECARS ...]    the manifests of FOLDER; their listings there or in SIDECARS, plain or .zst"""
import collections
import copy
import hashlib
import json
import re
import sys
from pathlib import Path

COMMON = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(COMMON))
import expect  # noqa: E402

PAGE = (COMMON.parents[2] / "docs" / "using-the-sets.md").read_text(encoding="utf-8")
guide = {}
exec(compile(re.search(r"^```python\n(.*?)^```", PAGE, re.M | re.S)[1], "using-the-sets.md", "exec"), guide)

checks = failures = 0
LARGEST = 20_000_000   # bytes of a listing that --set reads


def check(name, cond, detail=""):
    global checks, failures
    checks += 1
    if not cond:
        failures += 1
        print(f"FAIL {name}: {detail}")


def right_reading(block, listing):
    """The listing as a right reader gives it: it fails where an entry says so and the listing alone does not."""
    named = [p for e in block["cases"] if e["result"] == "error-on-access" for p in e.get("paths", [])]
    return [{**line, "errors": {"read": "refused"}} if n and any(guide["covers"](p, line["path"]) for p in named) and any(guide["may_fail"](line)) else line
            for n, line in enumerate(guide["corrected"](block, listing))]


def wrong_readings(block, mine):
    """(name, listing) of readers that are wrong in one object: one of an entry's paths where there is one."""
    paths = [p for e in block["cases"] for p in e.get("paths", [])]
    inside = lambda line: any(guide["covers"](p, line["path"]) for p in paths)  # noqa: E731
    closed = [x["path"] for x in mine[1:] if guide["shut"](x)]
    open_ = [n for n, x in enumerate(mine) if n and not any(x["path"] != c and guide["covers"](c, x["path"]) for c in closed)]
    names = {x["path"] for x in mine[1:]}
    spared = [x["path"] for e in [block, *block["cases"]] for x in e.get("right", []) + e.get("lenient", []) if "optional" in x]
    other = {x["path"] for e in block["cases"] for answer in e.get("also", []) for x in answer}   # of which another answer is right too
    open_ = [n for n in open_ if mine[n]["path"] not in other]
    held = lambda line: not any(guide["covers"](p, line["path"]) for p in spared)  # noqa: E731   the reader may leave the others out
    pick = lambda want: next((n for near in (True, False) for n in open_ if inside(mine[n]) == near and want(mine[n])), None)  # noqa: E731

    def changed(n, **new):
        return [*mine[:n], {**mine[n], **new}, *mine[n + 1:]]

    sound = lambda x: not guide["fails"](x) and not any(guide["may_fail"](x))  # noqa: E731
    n = pick(lambda x: sound(x) and x.get("content") and not guide["left_out"](block, x["path"], "content", x))
    if n is not None:
        yield "other bytes", changed(n, content={"sha256": "0" * 64})
    n = pick(lambda x: sound(x) and x.get("content") and held(x))
    if n is not None:
        yield "a byte too long", changed(n, size=(mine[n].get("size") or 0) + 1)
        yield "an error for a sound object", changed(n, errors={"read": "refused"})
        yield "an object is missing", [*mine[:n], *mine[n + 1:]]
        yield "an object twice", [*mine[:n], mine[n], *mine[n:]]
    if "/no such name" not in names and "/" not in closed:
        yield "an object that is not there", [*mine, {"path": "/no such name", "type": "file"}]
    full = {x["path"].rsplit("/", 1)[0] or "/" for x in mine[1:] if x["path"] != "/"}
    n = next((n for want in (lambda x: guide["fails"](x) and not guide["shut"](x), sound) for n in open_ if mine[n]["path"] in full and held(mine[n]) and want(mine[n])), None)
    if n is not None:   # one of which only an attribute fails, where there is one
        folder = mine[n]["path"]
        left = [x for x in mine if x is mine[0] or x["path"] == folder or not guide["covers"](folder, x["path"])]
        how = "with a failed attribute" if guide["fails"](mine[n]) else "that is sound"
        yield f"the content of a folder {how} is missing", left
        if guide["fails"](mine[n]):
            yield f"the content of a folder {how} is missing, with an error for the listing", \
                [left[0], *({**x, "errors": {"readdir": "EIO"}} if x["path"] == folder else x for x in left[1:])]
    n = pick(guide["fails"])
    if n is not None:
        yield "an error not noticed", changed(n, errors=None, **({"lvm:lv_active": "active"} if "lvm:lv_active" in mine[n] else {}))


def run_disk(name, block, listing, count):
    """The same for a disk whose listing has ranges."""
    hashed = lambda x: {"range": x["range"], **({"errors": x["errors"]} if x.get("errors") else {"sha256": x.get("sha256") or guide["hash_of_zeros"](x["range"][1])})}  # noqa: E731
    ends = lambda x: [x] if "sha256" in x or sum(x["range"]) - x["range"][0] <= 2 << 20 else [{**x, "range": [at, 1 << 20]} for at in (x["range"][0], sum(x["range"]) - (1 << 20))]  # noqa: E731
    mine = [{"disk": {k: listing[0]["disk"][k] for k in ("bytes", "sector_size")} | {"parent_chain": listing[0]["disk"].get("parent_chain", [])}}, *(hashed(y) for x in listing[1:] for y in ends(x))]
    refuses = block["open"] == "refuses"
    mild = refuses and all("lenient" in e for e in block["cases"] if e["result"] == "refuses")
    ways = [("read right", mine, False, not refuses or mild), ("read right, strictly", mine, True, not refuses),
            ("refused", None, False, refuses or any("may_refuse" in e for e in block["cases"])), ("another size", [{"disk": {**mine[0]["disk"], "bytes": 1}}, *mine[1:]], False, False),
            ("a parent that the disk does not have", [{"disk": {**mine[0]["disk"], "parent_chain": [*mine[0]["disk"]["parent_chain"], "x.vhd"]}}, *mine[1:]], False, False)]
    for what, want in (("other bytes", lambda x: "sha256" in x), ("an error not noticed", lambda x: "errors" in x)):
        n = next((n for n, x in enumerate(mine) if n and want(x)), None)
        if n is not None:
            ways.append((what, [*mine[:n], {"range": mine[n]["range"], "sha256": "0" * 64}, *mine[n + 1:]], False, False))
    n = next((n for n, x in enumerate(mine) if n and "sha256" in x), None)
    if n is not None:
        ways.append(("an error for sound data", [*mine[:n], {"range": mine[n]["range"], "errors": {"read": "EIO"}}, *mine[n + 1:]], False, False))
        ways.append(("a range is not read", [x for x in mine if "range" not in x or not listing[1]["range"][0] <= x["range"][0] < sum(listing[1]["range"])], False, False))
    lines, size = sorted(x["range"] for x in listing[1:]), listing[0]["disk"].get("bytes", 0)
    gap = next(([a, b - a] for a, b in zip([0, *map(sum, lines)], [*(x[0] for x in lines), size]) if a < b), None)
    if gap:
        ways += [(f"{what} where no line is", [*mine, {"range": gap, **answer}], False, not refuses or mild) for what, answer in (("an error", {"errors": {"read": "EIO"}}), ("data", {"sha256": "0" * 64}))]
        if lines and lines[0][0] + lines[0][1] == gap[0]:
            ways.append(("a range partly where no line is", [*mine, {"range": [gap[0] - 512, 1024], "sha256": "0" * 64}], False, False))
    ways.append(("a range behind the end", [*mine, {"range": [size, 512], "sha256": "0" * 64}], False, False))
    for what, got, strict, ok in ways:
        page, judged = guide["check"](block, listing, got, strict), expect.judge(block, listing, got, strict)
        check(f"{name}, {what}: {'passes' if ok else 'is caught'}, by the page and by expect.judge", (page == [], judged == []) == (ok, ok), f"{page[:2]} and {judged[:2]}")
        if count is not None:
            count[what, "accepted" if judged == [] else "caught"] += 1


def run(name, block, listing, count=None):
    """Whether the guide's code and expect.judge take the right reading, and each wrong one is caught. With a lenient answer
    the strict reader passes always, and the lenient one where it is asked for. Where both have the same errors, a strict test cannot tell them."""
    if any("range" in x for x in listing):
        return run_disk(name, block, listing, count)
    listing = [x for x in listing if "boot" not in x]
    if any("lenient" in e and "boot" not in e for e in block["cases"]):   # a boot fault's answers have the same listing
        strict, mild = (expect.answer(block, listing, x) for x in (False, True))
        split = [e for e in block["cases"] if "lenient" in e and "boot" not in e]
        alike = strict is not None and all(set() < expect.strict_faults(e, listing, split) <= expect.still_failing([e]).keys() for e in split)
        ways = [("strict", strict, False, True), ("strict, strictly", strict, True, True), ("lenient", mild, False, True), ("lenient, strictly", mild, True, False)]
        spared = expect.optional([x for e in split for x in e["lenient"]])
        if spared:
            ways.append(("lenient, without what may be missing", [x for n, x in enumerate(mild) if not n or not any(guide["covers"](p, x["path"]) for p in spared)], False, True))
        for what, mine, only, ok in ways:
            page, judged = guide["check"](block, listing, mine, only), expect.judge(block, listing, mine, only)
            ok = judged == [] if alike and what == "lenient, strictly" else ok
            check(f"{name}, the {what} reader: {'passes' if ok else 'is caught'}, by the page and by expect.judge", (page == [], judged == []) == (ok, ok), f"{page[:2]} and {judged[:2]}")
            if count is not None:
                count[f"the {what} reader", "caught" if page else "accepted"] += 1
        return

    def both(what, mine):
        said, judged = guide["check"](block, listing, mine), expect.judge(block, listing, mine)
        check(f"{name}, {what}: the page and expect.judge agree", bool(said) == bool(judged), f"{said[:2]} and {judged[:2]}")
        return said

    if block["open"] == "refuses":
        check(f"{name}: a refusal is right", both("refused", None) == [])
        wrong = [("opened", listing)]
        if any("line" in x for x in block.get("right", [])):
            wrong.append(("opened, as the lenient reader does it", guide["corrected"](block, listing)))
    else:
        mine = right_reading(block, listing)
        said = both("read right", mine)
        check(f"{name}: the right reading passes", said == [], said[:2])
        wrong = [("refused", None), *wrong_readings(block, mine)]
        for e in block["cases"]:
            for n, changes in enumerate(e.get("also", []), 1):
                one = right_reading({**block, "cases": [{k: v for k, v in x.items() if k != "also"} for x in block["cases"]], "right": guide["with_answer"](block, changes)["right"]}, listing)
                said = both(f"answer {n} of `also` of {e['id']}", one)
                check(f"{name}: answer {n} of `also` of {e['id']} passes", said == [], said[:2])
                check(f"{name}: answer {n} of `also` of {e['id']} is another one", guide["check_one"](block, listing, one, False) != [])
                wrong += [(f"{what}, beside answer {n} of `also`", x) for what, x in list(wrong_readings(block, one))[:2]]
    for what, mine in wrong:
        caught = both(what, mine) != []
        unknown = what == "an object that is not there" and block["open"] == "unlisted"   # nobody knows what else is there
        wide = what == "refused" and (expect.all_faults(block) or any("may_refuse" in e for e in block["cases"]))
        check(f"{name}, {what}: " + ("accepted" if wide else "caught"), not caught if wide else caught or unknown)
        if count is not None:
            count[what, "caught" if caught else "accepted"] += 1


def made_up():
    line = lambda path, **more: {"path": path, "type": "file", "size": 3, "mtime": "t", "content": {"sha256": "aa", "holes": [[1, 1]]}, "errors": None, **more}  # noqa: E731
    first = {"fixture": "x", "volume": {"format": "x", "label": "L", "uuid": None}}
    folder = lambda path, **more: line(path, type="dir", size=None, content=None, **more)  # noqa: E731
    listing = [first, folder("/"), line("/a"), folder("/bad", errors={"readdir": "EIO"}), line("/lost", type="other", size=None, content=None, errors={"lstat": "EIO"}),
               line("/skipped", content=None), line("/twice", size=1), line("/twice", size=2), line("/x", errors={"getxattr:user.a": "E2BIG", "FS_IOC_FIEMAP": "EUCLEAN"})]
    entry = lambda **more: {"id": "X-VAL-A-001", "paths": ["/a"], "form": "f", "result": "reads-as-valid", "proven": False, "unproven": "no-reader", **more}  # noqa: E731
    block = lambda *entries, word="ok": {"open": word, "cases": list(entries)}  # noqa: E731
    run("plain", block(entry()), listing)
    run("named", block(entry(paths=["/x", "/skipped"], result="error-on-access")), listing)
    boot = lambda **more: {"id": "X-DMG-B-001", "volume": True, "boot": True, "result": "error-on-access", "edit": "e", **more}  # noqa: E731
    run("boot catalog", block(boot()), listing)
    run("boot entry, with a lenient answer", block(boot(boot=[0], lenient=[])), listing)
    with_boots = [listing[0], {"boot": 0}, {"boot": 1}, *listing[1:]]
    check("boot lines are passed over, here and in expect.judge", guide["check"](block(boot()), with_boots, with_boots) == expect.judge(block(boot()), with_boots, with_boots) == [])
    run("refused", block(entry(result="refuses"), word="refuses"), [{"fixture": "x", "volume": {"state": "refused"}}])
    disk = [{"fixture": "x", "disk": {"format": "vhd", "bytes": 1 << 23, "sector_size": 512}}, {"range": [0, 512], "sha256": "aa"}, {"range": [512, 5 << 20], "zeros": True},
            {"range": [6 << 20, 512], "errors": {"read": "EIO"}}]
    whole = lambda **more: {"id": "X-VAL-A-002", "volume": True, "result": "reads-as-valid", **more}  # noqa: E731
    run("a disk with ranges", block(whole()), disk)
    run("a disk with a parent", block(whole()), [{**disk[0], "disk": {**disk[0]["disk"], "parent_chain": ["x-img1.vhd"]}}, *disk[1:]])
    copied = {"images": [{"file": "x-img0.vhd", "place": "child/disk.vhd"}, {"file": "x-img1.vhd", "place": "base/parent.vhd"}, {"file": "x-img2.vhd", "place": "base.vhd"}]}
    opened = [Path("made-up", "child", "..", "base", "parent.vhd"), Path("made-up", "base.vhd"), Path("made-up", "other.vhd")]
    named = guide["parent_names"](copied, "made-up", [str(p.absolute()) for p in opened])
    check("the parents by the names of the release files", named[:2] == ["x-img1.vhd", "x-img2.vhd"] and named[2].endswith("other.vhd"), named)
    run("a disk that may be refused", block(whole(may_refuse="a log waits")), disk)
    soft = {"cases": [{"id": "X", "result": "error-on-access", "lenient": [{"path": "volume", "field": "ranges", "value": [{"range": [0, 512], "sha256": "bb"}]}]}], "open": "ok"}
    broken = [disk[0], {"range": [0, 512], "errors": {"read": "EIO"}}]
    for what, given, strict, good in (("its data", {"sha256": "bb"}, False, True), ("its data, of a strict reader", {"sha256": "bb"}, True, False), ("an error", {"errors": "x"}, True, True), ("other data", {"sha256": "cc"}, False, False)):
        check(f"lenient ranges: {what}", (not guide["check_disk"](soft, broken, [{"disk": {}}, {"range": [0, 512], **given}], strict)) == good)
    run("a disk that is refused, or read by a lenient reader", block(whole(result="refuses", lenient=[]), word="refuses"), disk)

    def said(what, want, mine, *entries, lines=listing):
        got = [(path, field) for path, field in ((p, w.split(" ")[0]) for _, p, w in guide["check"](block(*(entries or [entry()])), lines, mine))]
        check(what, got == want, f"{got}, not {want}")

    def but(path, **new):
        return [listing[0], *({**x, **new} if x["path"] == path else x for x in listing[1:])]

    less = lambda x: {k: v for k, v in x.items() if k not in ("mtime", "size")}  # noqa: E731
    said("a reader without some fields, and without holes", [], [listing[0], *(less({**x, "content": x["content"] and {"sha256": "aa"}}) for x in listing[1:])])
    said("holes that the reader reports are compared", [("/a", "content")], but("/a", content={"sha256": "aa", "holes": []}))
    said("a skipped object may fail", [], but("/skipped", errors={"open": "x"}))
    said("an attribute limit is no failure", [("/x", "an")], but("/x", errors={"listxattr": "x"}))
    twice = {"case": "X-VAL-A-001", "path": "/new", "line": {"type": "file", "size": None, "content": None, "errors": {"read": "EIO"}}}
    run("a lenient line for the object of a line of `right`", {**block(entry(paths=["/new"], result="error-on-access",
        lenient=[{"path": "/new", "line": {"type": "file", "size": 8, "content": {"sha256": "bb"}, "errors": None}}])), "right": [twice]}, listing)
    for name, fails in (("system.posix_acl_access", True), ("user.a", False)):
        denied = [*listing, line("/acl", errors={f"getxattr:{name}": "ENOTSUP"})]
        run(f"ENOTSUP of {name}", block(entry(paths=["/acl"], result="error-on-access" if fails else "reads-as-valid")), denied)
        said(f"ENOTSUP of {name}, and the reader gives no error", [("/acl", "no")] if fails else [], [*listing, line("/acl")], lines=denied)
    pair = [first, line("/t", size=1), line("/t", size=2)]
    change = lambda size: [{"path": "/t", "line": {"size": size}}]  # noqa: E731
    for name, applied in (("the page", guide["applied"]), ("expect.py", expect.applied)):
        got = [(x.get("nth", 1), x["size"]) for x in applied(change(7), applied(change(9), pair))[1:]]
        check(f"a line changed twice keeps its place: {name}", got == [(1, 7), (2, 2)], got)
    local = {**block(entry()), "right": [{"case": "X-VAL-A-001", "path": "/a", "field": "mtime", "value": "2026-01-02T03:04:05.000000000"}]}
    for what, time, ok in (("the clock reading", "2026-01-02T03:04:05.000000000", True), ("taken for UTC", "2026-01-02T03:04:05.000000000Z", False), ("shifted", "2026-01-02T04:04:05.000000000", False)):
        mine = but("/a", mtime=time)
        check(f"a local time without a zone, {what}", (guide["check"](local, listing, mine) == [], expect.judge(local, listing, mine) == []) == (ok, ok))
    said("the type of an object without lstat", [], but("/lost", type="dir"))
    said("what lies below a folder that fails", [], [*listing, line("/bad/more")])
    attribute = [first, folder("/", errors={"listxattr": "EIO"}), line("/a"), folder("/d"), line("/d/b")]
    run("a failed attribute of the root", block(entry(paths=["/"], result="error-on-access")), attribute)
    for what, errors in (("", {"listxattr": "EIO"}), (", and the reader cannot list it", {"readdir": "EIO"})):
        said("a folder with a failed attribute has to show its content" + what, [("/a", "there"), ("/d", "there"), ("/d/b", "there")],
             [first, folder("/", errors=errors)], entry(paths=["/"], result="error-on-access"), lines=attribute)
    said("a folder that only the reader cannot list is one difference", [("/d", "an")], [*attribute[:3], folder("/d", errors={"open": "x"})], lines=attribute)
    said("of two lines with one path the second counts too", [("/twice", "size")], [*listing[:7], {**listing[7], "size": 1}, *listing[8:]])
    said("one of two lines with one path", [("/twice", "there")], [*listing[:7], *listing[8:]])
    said("the first line is compared", [("volume", "label")], [{"volume": {"label": "M"}}, *listing[1:]])
    fixed = {**block(entry()), "right": [{"case": "X-VAL-A-001", "path": "/a", "field": "size", "value": 9}, {"case": "X-VAL-A-001", "path": "/skipped", "absent": True},
                                         {"case": "X-VAL-A-001", "path": "volume", "field": "label", "value": "R"}, {"case": "X-VAL-A-001", "path": "/new", "line": {"type": "file"}}],
             "not_compared": [{"case": "X-VAL-B-002", "path": "/twice", "field": "size"}]}
    right = [{**first, "volume": {**first["volume"], "label": "R"}}, *({**x, "size": 9} if x["path"] == "/a" else x for x in listing[1:] if x["path"] != "/skipped"),
             line("/new")]
    unlisted = {**block(entry()), "open": "unlisted", "linux": "refuses", "right": [{"case": "X-VAL-A-001", "path": "/a", "line": {"type": "file"}}]}
    none = [{"fixture": "x", "volume": {"state": "refused"}}]
    lenient = {**block(entry(result="refuses", lenient=[{"path": "/a", "line": {"type": "file", "size": 3}}, {"path": "volume", "field": "label", "value": "R"}]), word="refuses")}
    strict = {**lenient, "cases": [entry(result="refuses")]}
    label = lambda text: {**first, "volume": {**first["volume"], "label": text}}  # noqa: E731
    null = {**block(entry()), "right": [{"case": "X-VAL-A-001", "path": "/a", "field": "mtime", "value": None}, {"case": "X-VAL-A-001", "path": "volume", "field": "label", "value": None}]}
    skip = {**block(entry()), "not_compared": ["label", "mtime"]}
    skip_but = {**skip, "right": [{"case": "X-VAL-A-001", "path": "/a", "field": "mtime", "value": "u"}]}
    has = lambda mtime, text, lines=listing: [label(text), *({**x, "mtime": mtime} if x["path"] == "/a" else x for x in lines[1:])]  # noqa: E731
    gone = [{"volume": {k: v for k, v in first["volume"].items() if k != "label"}}, *({k: v for k, v in x.items() if k != "mtime"} if x["path"] == "/a" else x for x in listing[1:])]
    for what, b, lines, mine, ok in (("the corrected answer", fixed, listing, right, True), ("Linux's answer", fixed, listing, listing, False),
                                     ("a field that is not compared", fixed, listing, [{**x, "size": 8} if x.get("path") == "/twice" else x for x in right], True),
                                     ("unlisted, opened", unlisted, none, [first, line("/a"), line("/b")], True), ("unlisted, refused", unlisted, none, None, False),
                                     ("unlisted, without the known object", unlisted, none, [first, line("/b")], False),
                                     ("may be refused or read: refused", lenient, none, None, True), ("read right", lenient, none, [label("R"), line("/a")], True), ("read with one more", lenient, none, [label("R"), line("/a"), line("/b")], False),
                                     ("read with another size", lenient, none, [label("R"), line("/a", size=4)], False), ("read with another label", lenient, none, [first, line("/a")], False),
                                     ("read without the object", lenient, none, [label("R"), line("/b")], False), ("read, and the object fails", lenient, none, [label("R"), line("/a", errors={"read": "x"})], False),
                                     ("has to be refused, and is read right", strict, none, [label("R"), line("/a")], False),
                                     ("null is right: null", null, listing, has(None, None), True), ("null is right: left out", null, listing, gone, True),
                                     ("null is right: Linux's value", null, listing, has("t", None), False), ("null is right for the volume", null, listing, has(None, "L"), False),
                                     ("fields that are not compared", skip, listing, has("u", "M"), True), ("others are", skip, listing, [{**x, "size": 9} if x.get("path") == "/a" else x for x in listing], False),
                                     ("not compared, but corrected here", skip_but, listing, has("u", "M"), True), ("and wrong", skip_but, listing, has("t", "M"), False)):
        page, judged = guide["check"](b, lines, mine), expect.judge(b, lines, mine)
        check(f"{what}: {'passes' if ok else 'is caught'}, here and in expect.judge", (page == [], judged == []) == (ok, ok), f"{page[:3]} and {judged[:3]}")

    sha = lambda text: {"sha256": text, "holes": []}  # noqa: E731
    to = lambda path, **new: [{"path": path, "field": k, "value": v} for k, v in new.items()]  # noqa: E731
    bad = [first, folder("/"), folder("/d"), line("/d/a", size=None, content=None, errors={"read": "EBADMSG"}), line("/d/b"), line("/x")]
    good = lambda *changed, lines=bad: [first, *(dict((x["path"], x) for x in changed).get(x["path"], x) for x in lines[1:])]  # noqa: E731
    read, fail = line("/d/a", content=sha("cc")), {"errors": {"read": "bad"}, "content": None}
    at_a = entry(paths=["/d/a"], result="error-on-access", lenient=to("/d/a", errors=None, size=3, content=sha("cc")))
    listed = good(read)                                                                       # Linux reads on: the listing is the lenient answer
    at_l = entry(paths=["/d/a"], result="error-on-access", lenient=[])
    shut_ = [first, folder("/"), folder("/d", errors={"readdir": "EIO"}), line("/x")]
    at_d = entry(paths=["/d"], result="error-on-access", lenient=[*to("/d", errors=None), {"path": "/d/a", "line": {"type": "file", "size": 1}}])
    opened = [folder("/d"), line("/d/a", size=1)]
    out = lambda *paths: [{"case": "X-VAL-A-001", "path": p, "field": "name"} for p in paths]  # noqa: E731
    twins = [first, folder("/"), folder("/d"), line("/d/a", size=3), line("/d/b", size=9)]
    spelled = lambda *sizes: [*twins[:3], *(line(f"/d/zz{n}", size=s) for n, s in enumerate(sizes))]  # noqa: E731
    sized = good({**folder("/d"), "size": 1}, lines=listed)
    hidden = {**block(entry()), "not_compared": [{"case": "X-VAL-A-001", "path": "/d", "field": "name", "below": True}]}
    crypt = [first, folder("/"), folder("/d"), folder("/d/A"), line("/d/A/B", size=3), line("/d/A/C", size=9), folder("/d/D"), line("/d/D/E", size=None), folder("/d/F"), line("/x")]
    coded = lambda **new: [first, *({**x, "path": re.sub(r"[A-F]", lambda m: new.get(m[0], m[0].lower() * 2), x["path"])} for x in crypt[1:])]  # noqa: E731
    other = lambda path, lines=None, **new: [{**x, **new} if x.get("path") == path else x for x in lines or coded()]  # noqa: E731
    many = [*crypt[:3], *(line(f"/d/{n:03}", size=n % 7) for n in range(400))]
    turned = [*crypt[:3], *(line(f"/d/z{n:03}", size=n % 7) for n in reversed(range(400)))]
    must, sound = entry(paths=["/d/a"], result="error-on-access"), entry(paths=["/d/b"]) | {"id": "X-VAL-B-002"}
    above = [first, folder("/"), folder("/d", errors={"readdir": "x"}), line("/x")]
    both = good(line("/x", **fail), lines=bad)
    wide = {k: v for k, v in entry(result="error-on-access", volume=True, lenient=to("/x", errors=None, content=sha("aa") | {"holes": [[1, 1]]})).items() if k != "paths"} | {"id": "X-VAL-W-003"}
    uuid = entry(paths=["volume"], result="error-on-access", lenient=to("volume", uuid="77"))
    named = lambda text: [{**first, "volume": {**first["volume"], "uuid": text}}, *listed[1:]]  # noqa: E731
    whole = lambda *entries, **more: {"open": "refuses", "cases": list(entries), **more}  # noqa: E731
    all_ = entry(result="refuses", lenient=[{"path": "/", "line": {"type": "dir"}}, {"path": "/a", "line": {"type": "file", "size": 3}}, *to("volume", label="R")])
    beside = entry(paths=["/x"], result="error-on-access", lenient=[]) | {"id": "X-VAL-B-002"}
    eio = {"read": "EIO"}
    both_fail = block(entry(paths=["/d/a"], result="error-on-access", lenient=to("/d/a", errors=eio, size=3)))
    one_reads = block(entry(paths=["/d/a", "/x"], result="error-on-access", lenient=[*to("/d/a", errors=eio), *to("/x", errors=None, content=sha("aa"))]))
    had = block(entry(paths=["/d"], result="error-on-access", lenient=[*to("/d", errors=None), {"path": "/d/a", "line": {"type": "file", "size": 1, "errors": {"open": "EIO"}}}]))
    partly = block(entry(paths=["/d"], result="error-on-access", lenient=[*to("/d", errors={"readdir": "EIO"}), {"path": "/d/a", "line": {"type": "file", "size": 1}}, {"path": "/d/b", "line": {"type": "file", "size": 2}}]))
    half = lambda *names: [first, folder("/"), folder("/d", errors={"readdir": "x"}), *names, line("/x")]  # noqa: E731
    dead = whole(entry(result="refuses", lenient=[{"path": "/", "line": {"type": "dir"}}, {"path": "/a", "line": {"type": "file", "size": 3, "errors": eio}}]))
    dark = whole(entry(result="refuses", lenient=[{"path": "/", "line": {"type": "dir", "errors": {"readdir": "EIO"}}}]))
    odd = whole(entry(result="refuses", lenient=to("/d/a", errors=eio)), linux="ok")
    attr = whole(entry(result="refuses", lenient=to("/d/a", errors={"getxattr:user.a": "EIO"})), linux="ok")
    for what, b, lines, mine, strict, either in (
            ("the damaged file fails", block(at_a), bad, bad, True, True), ("and is read", block(at_a), bad, good(read), False, True),
            ("read with other bytes", block(at_a), bad, good({**read, "content": sha("dd")}), False, False), ("read with another size", block(at_a), bad, good({**read, "size": 4}), False, False),
            ("it is left out", block(at_a), bad, [x for x in bad if x.get("path") != "/d/a"], False, False), ("its folder fails", block(at_a), bad, [*good(folder("/d", errors={"readdir": "x"}))[:3], bad[5]], True, True),
            ("the volume is refused", block(at_a), bad, None, True, True), ("a sound file fails with it", block(at_a), bad, good(line("/x", **fail)), False, False),
            ("the listing has the data, and it is read", block(at_l), listed, listed, False, True), ("and the reader reports the fault", block(at_l), listed, good({**read, **fail}, lines=listed), True, True),
            ("and it reads other bytes", block(at_l), listed, good({**read, "content": sha("dd")}, lines=listed), False, False),
            ("a folder that fails", block(at_d), shut_, shut_, True, True), ("and is listed", block(at_d), shut_, [first, folder("/"), *opened, line("/x")], False, True),
            ("listed, and empty", block(at_d), shut_, [first, folder("/"), opened[0], line("/x")], False, False), ("listed with one more", block(at_d), shut_, [first, folder("/"), *opened, line("/d/z"), line("/x")], False, False),
            ("two cases, both strict", block(at_l, beside), listed, good({**read, **fail}, line("/x", **fail), lines=listed), True, True), ("one of them", block(at_l, beside), listed, good({**read, **fail}, lines=listed), False, True),
            ("refused", whole(all_), none, None, True, True), ("opened", whole(all_), none, [label("R"), folder("/"), line("/a")], False, True),
            ("opened with one more", whole(all_), none, [label("R"), folder("/"), line("/a"), line("/b")], False, False), ("opened with another label", whole(all_), none, [first, folder("/"), line("/a")], False, False),
            ("Linux opens it, and so does the reader", whole(entry(result="refuses", lenient=[]), linux="ok"), listed, listed, False, True),
            ("and it reads other bytes than Linux", whole(entry(result="refuses", lenient=[]), linux="ok"), listed, good({**read, "content": sha("dd")}, lines=listed), False, False),
            ("two cases refuse it, and one has no lenient answer", whole(all_, entry(result="refuses") | {"id": "X-VAL-B-002"}), none, [label("R"), folder("/"), line("/a")], False, False),
            ("all are faults, without lenient: the volume is refused", block(must), bad, None, True, True), ("the folder above fails", block(must), bad, above, True, True),
            ("the folder above fails, and an object is invented in it", block(must), bad, [*above, line("/d/new")], False, False),
            ("beside a case that reads: the volume is refused", block(must, sound), bad, None, False, False), ("the folder above fails there", block(must, sound), bad, above, False, False),
            ("with lenient it is no other way", block(at_a, sound), bad, None, False, False), ("nor for the folder", block(at_a, sound), bad, above, False, False),
            ("the whole volume and another case: lenient for the first", block(wide, must), both, good(line("/x"), lines=both), False, True), ("lenient for the other too", block(wide, must), both, good(line("/x"), read, lines=both), False, False),
            ("lenient fails there too: Linux's line", both_fail, bad, bad, True, True), ("with the size", both_fail, bad, good(line("/d/a", size=3, **fail)), True, True),
            ("with another size", both_fail, bad, good(line("/d/a", size=4, **fail)), True, False), ("without the error", both_fail, bad, good(line("/d/a", size=3)), False, False),
            ("lenient fails at one of two: both fail", one_reads, both, both, True, True), ("one is read", one_reads, both, good(line("/x", content=sha("aa")), lines=both), False, True),
            ("both are read", one_reads, both, good(line("/x", content=sha("aa")), read, lines=both), False, False), ("the wrong one is read", one_reads, both, good(read, lines=both), False, False),
            ("a folder is listed, and its file fails", had, shut_, [first, folder("/"), folder("/d"), line("/d/a", size=1, **fail), line("/x")], False, True),
            ("and its file does not fail", had, shut_, [first, folder("/"), folder("/d"), line("/d/a", size=1), line("/x")], False, False), ("and its file is missing", had, shut_, [first, folder("/"), folder("/d"), line("/x")], False, False),
            ("a folder is listed in part, with an error", partly, shut_, half(line("/d/a", size=1), line("/d/b", size=2)), True, True), ("it is not listed", partly, shut_, half(), True, True),
            ("in part, and one is missing", partly, shut_, half(line("/d/a", size=1)), True, False), ("in part, and one more", partly, shut_, half(line("/d/a", size=1), line("/d/b", size=2), line("/d/c")), True, False),
            ("in part, without an error", partly, shut_, [first, folder("/"), folder("/d"), line("/d/a", size=1), line("/d/b", size=2), line("/x")], False, False),
            ("a refused volume is opened, and its file fails", dead, none, [first, folder("/"), line("/a", **fail)], False, True), ("the file has another size", dead, none, [first, folder("/"), line("/a", size=4, **fail)], False, False),
            ("the file does not fail", dead, none, [first, folder("/"), line("/a")], False, False), ("the file is missing", dead, none, [first, folder("/")], False, False),
            ("the root fails", dark, none, [first, folder("/", errors={"readdir": "x"})], False, True), ("the root is empty", dark, none, [first, folder("/")], False, False), ("the root fails, and has a file", dark, none, [first, folder("/", errors={"readdir": "x"}), line("/a")], False, False),
            ("the listing has the content, and lenient an error", odd, listed, good({**read, **fail}, lines=listed), False, True), ("the error, and part of the content", odd, listed, good({**read, "errors": {"read": "x"}, "content": sha("ee")}, lines=listed), False, True),
            ("the content without an error", odd, listed, listed, False, False), ("an attribute fails: other content", attr, listed, good({**read, "errors": {"getxattr:user.a": "x"}, "content": sha("ee")}, lines=listed), False, False),
            ("an attribute fails", attr, listed, good({**read, "errors": {"getxattr:user.a": "x"}}, lines=listed), False, True),
            ("a field of the volume: null", block(uuid), listed, listed, True, True), ("its value", block(uuid), listed, named("77"), False, True), ("another value", block(uuid), listed, named("78"), False, False),
            ("no split: the fault has to be reported", block(entry(paths=["/d/a"], result="error-on-access")), bad, good(read), False, False),
            ("a field that nothing defines here", {**block(entry()), "not_compared": [{"case": "X-VAL-A-001", "path": "/x", "field": "size"}]}, listed, good(line("/x", size=9), lines=listed), True, True),
            ("and of another object", {**block(entry()), "not_compared": [{"case": "X-VAL-A-001", "path": "/x", "field": "size"}]}, listed, good(line("/d/b", size=9), lines=listed), False, False),
            ("any name", {**block(entry()), "not_compared": out("/d/a", "/d/b")}, twins, spelled(9, 3), True, True), ("any name, and another size", {**block(entry()), "not_compared": out("/d/a", "/d/b")}, twins, spelled(9, 4), False, False),
            ("any name, and one is missing", {**block(entry()), "not_compared": out("/d/a", "/d/b")}, twins, spelled(3), False, False), ("any name for one alone", {**block(entry()), "not_compared": out("/d/a")}, twins, spelled(9, 3), False, False),
            ("other names below", hidden, crypt, coded(), True, True), ("in another order", hidden, crypt, coded(A="z", D="y", F="x", B="q", C="p"), True, True), ("the listing's names", hidden, crypt, crypt, True, True),
            ("other names, and one is missing", hidden, crypt, coded()[:4] + coded()[5:], False, False), ("other names, and one more", hidden, crypt, [*coded(), line("/d/ff/z")], False, False),
            ("other names, and another size", hidden, crypt, other("/d/aa/bb", size=4), False, False), ("other names, and a field that is left out", hidden, crypt, [{k: v for k, v in x.items() if k != "size"} for x in coded()], True, True),
            ("other names, in another folder", hidden, crypt, [{**x, "path": "/d/ff/cc"} if x.get("path") == "/d/aa/cc" else x for x in coded()], False, False),
            ("other names, and what Linux did not say", hidden, crypt, other("/d/dd/ee", size=77), True, True), ("and another name of the folder itself", hidden, crypt, [{**x, "path": x["path"].replace("/d", "/k", 1)} if "path" in x else x for x in coded()], False, False),
            ("without the rule", block(entry()), crypt, coded(), False, False), ("other names of many", hidden, many, turned, True, True), ("other names of many, and one is wrong", hidden, many, [*turned[:-1], line("/d/z", size=8)], False, False),
            ("a type of object", {**block(entry()), "not_compared": [{"field": "size", "type": "dir"}]}, sized, good({**folder("/d"), "size": 9}, lines=sized), True, True),
            ("and not another type", {**block(entry()), "not_compared": [{"field": "size", "type": "dir"}]}, sized, good(line("/x", size=9), lines=sized), False, False),
            ("below a folder", {**block(entry()), "not_compared": [{"case": "X-VAL-A-001", "path": "/d", "field": "size", "below": True}]}, listed, good(line("/d/b", size=9), lines=listed), True, True),
            ("not the folder", {**block(entry()), "not_compared": [{"case": "X-VAL-A-001", "path": "/d", "field": "size", "below": True}]}, sized, good({**folder("/d"), "size": 9}, lines=sized), False, False)):
        for only, ok in ((True, strict), (False, either)):
            page, judged = guide["check"](b, lines, mine, only), expect.judge(b, lines, mine, only)
            check(f"lenient: {what}{', strictly' * only}: {'passes' if ok else 'is caught'}, here and in expect.judge", (page == [], judged == []) == (ok, ok), f"{page[:3]} and {judged[:3]}")
        if any("lenient" in e for e in b["cases"]) and len(b["cases"]) == 1:
            run(what, b, lines)

    # an object that failed stands in for no other one where the names are free: the case at /d/a is the locked file, beside a link
    locked = [first, folder("/"), folder("/d"), {"path": "/d/a", "type": "file", "size": 3, "errors": {"open": "ENOKEY"}}, {"path": "/d/b", "type": "symlink", "size": 3}]
    free = {"every name below": [{"case": "X-VAL-A-001", "path": "/d", "field": "name", "below": True}], "the name of each": [{"case": "X-VAL-A-001", "path": p, "field": "name"} for p in ("/d/a", "/d/b")]}
    bad_link, no_type = {"path": "/d/k", "type": "symlink", "errors": {"readlink": "x"}}, {"path": "/d/k", "errors": {"lstat": "x"}}
    link, locked_file = {"path": "/d/k", "type": "symlink", "size": 3}, {"path": "/d/m", "type": "file", "size": 3, "errors": {"read": "x"}}
    for how, rows in free.items():
        b = {**block(entry(paths=["/d/a"], result="error-on-access")), "not_compared": rows}
        for what, more, case_fails, ok in (("both", [link, locked_file], False, True), ("the file failed without a type", [link, {**no_type, "path": "/d/m"}], False, True),
                                           ("the link failed, and no file", [bad_link], True, False), ("one failed without a type, and nothing else", [no_type], True, False),
                                           ("the link failed, and the file is read", [bad_link, line("/d/m", size=3)], True, False), ("one failed without a type, and the file is read", [no_type, line("/d/m", size=3)], True, False),
                                           ("the link failed, and the file", [bad_link, locked_file], False, False), ("the link alone", [link], True, False)):
            page, judged = guide["check"](b, locked, [*locked[:3], *more]), expect.judge(b, locked, [*locked[:3], *more])
            check(f"{how}: {what}: here and in expect.judge", (page == [], judged == [], any("X-VAL-A-001" in str(x) for x in page), any(i == "X-VAL-A-001" for i, _ in judged)) == (ok, ok, case_fails, case_fails), f"{page[:3]} and {judged[:3]}")

    a, b2 = line("/d/a", size=1), line("/d/a", size=2)
    pair = [first, folder("/"), folder("/d"), a, b2]
    fix = lambda **more: {"case": "X-VAL-A-001", "path": "/d/a", **more}  # noqa: E731
    second, gone2, third = [fix(field="size", value=5, nth=2)], [fix(absent=True, nth=2)], [fix(line={"type": "file", "size": 7}, nth=3)]
    s = lambda n, **more: line("/d/a", size=n, **more)  # noqa: E731
    for what, right, mine, ok in (
            ("as listed", [], [a, b2], True), ("in the other order", [], [b2, a], True), ("the first twice", [], [a, a], False), ("one of them", [], [b2], False), ("three", [], [a, b2, b2], False),
            ("the second corrected", second, [a, s(5)], True), ("the other order", second, [s(5), a], True), ("Linux's", second, [a, b2], False), ("both have it", second, [s(5), s(5)], False),
            ("one goes", gone2, [a], True), ("the wrong one is left", gone2, [b2], False), ("both are left", gone2, [a, b2], False),
            ("the first goes", [fix(absent=True, nth=1)], [b2], True), ("one more", third, [s(7), a, b2], True), ("without it", third, [a, b2], False),
            ("null is right for the second", [fix(field="mtime", value=None, nth=2)], [{**b2, "mtime": None}, a], True), ("and not the listing's", [fix(field="mtime", value=None, nth=2)], [a, b2], False)):
        b = {**block(entry()), "right": right}
        page, judged = guide["check"](b, pair, [*pair[:3], *mine]), expect.judge(b, pair, [*pair[:3], *mine])
        check(f"two lines, {what}: {'passes' if ok else 'is caught'}, here and in expect.judge", (page == [], judged == []) == (ok, ok), f"{page[:3]} and {judged[:3]}")
        check(f"two lines, {what}: corrected alike", guide["corrected"](b, pair) == expect.corrected(b, pair))
    for nth, ok in ((2, True), (1, False)):
        b = {**block(entry()), "right": [fix(absent=True, nth=1)], "not_compared": [fix(field="size", nth=nth)]}
        page, judged = guide["check"](b, pair, [*pair[:3], s(9)]), expect.judge(b, pair, [*pair[:3], s(9)])
        check(f"two lines, the first goes, and the second keeps its number: {nth} is not compared", (page == [], judged == []) == (ok, ok), f"{page} and {judged}")
    skipped = {**block(entry()), "not_compared": ["size"], "right": second}
    for what, mine, ok in (("a field not compared, but corrected in the second", [s(8), s(5)], True), ("and wrong there", [a, s(8)], False)):
        page, judged = guide["check"](skipped, pair, [*pair[:3], *mine]), expect.judge(skipped, pair, [*pair[:3], *mine])
        check(f"two lines, {what}", (page == [], judged == []) == (ok, ok), f"{page} and {judged}")
    many = [*pair[:3], *(s(n) for n in range(9))]
    check("more lines than are tried in each order", guide["check"](block(entry()), many, many) == expect.judge(block(entry()), many, many) == [])

    tree = [first, folder("/"), line("/a"), folder("/d"), line("/d/b"), line("/c", size=None)]
    broken = lambda *lenient: {"open": "refuses", "linux": "ok", "cases": [{"id": "X-DMG-A-001", "volume": True, "edit": "e", "result": "refuses", "lenient": list(lenient), "proven": False, "unproven": "no-reader"}]}  # noqa: E731
    may = lambda path: {"path": path, "optional": True}  # noqa: E731
    without = lambda *paths, lines=tree: [x for x in lines if x.get("path") not in paths]  # noqa: E731
    put = lambda path, **new: [{**x, **new} if x.get("path") == path else x for x in tree]  # noqa: E731
    one, size, dirs = broken(may("/c")), broken(may("/c"), {"path": "/c", "field": "size", "value": 4}), broken(may("/d"))
    fixed = {**block(entry()), "right": [{"case": "X-VAL-A-001", **may("/c")}]}
    added = {**block(entry()), "right": [{"case": "X-VAL-A-001", **may("/n")}, {"case": "X-VAL-A-001", "path": "/n", "line": {"type": "file", "size": 3}}]}
    for what, b, mine, ok in (
            ("listed", one, tree, True), ("not listed", one, without("/c"), True), ("refused", one, None, True), ("listed wrong", one, put("/c", mtime="u"), False), ("listed twice", one, [*tree, line("/c")], False),
            ("an error where it is", one, put("/c", errors={"read": "x"}), False), ("another is missing", one, without("/a"), False), ("both are missing", one, without("/a", "/c"), False),
            ("under another name", one, [*without("/c"), line("/k")], False), ("with its own value", size, put("/c", size=4), True), ("and another one", size, put("/c", size=5), False),
            ("and not listed", size, without("/c"), True), ("a folder, with what is in it", dirs, tree, True), ("a folder that is missing with it", dirs, without("/d", "/d/b"), True),
            ("a folder without what is in it", dirs, without("/d/b"), False), ("what is in a folder that is missing", dirs, [*without("/d", "/d/b"), line("/d/b", size=9)], False),
            ("in `right`, listed", fixed, tree, True), ("in `right`, not listed", fixed, without("/c"), True), ("in `right`, wrong", fixed, put("/c", mtime="u"), False), ("in `right`, another is missing", fixed, without("/a"), False),
            ("a line that is added, listed", added, [*tree, line("/n")], True), ("a line that is added, not listed", added, tree, True), ("a line that is added, wrong", added, [*tree, line("/n", size=4)], False)):
        page, judged = guide["check"](b, tree, mine), expect.judge(b, tree, mine)
        check(f"optional: {what}: {'passes' if ok else 'is caught'}, here and in expect.judge", (page == [], judged == []) == (ok, ok), f"{page[:3]} and {judged[:3]}")
    check("optional: a strict test", guide["check"](one, tree, without("/c"), True) and expect.judge(one, tree, without("/c"), True))
    for what, b in (("a mark", one), ("a mark and a value", size), ("a folder", dirs)):
        run(f"optional, {what}", b, tree)

    data = b"abc" + bytes(4) + b"def" + b"??" + b"g"
    content = {"holes": [[3, 4]], "ranges": [{"offset": 0, "length": 3, "kind": "content"}, {"offset": 10, "length": 2, "kind": "undefined"}]}
    of = lambda b, c: guide["content_sha256"](lambda at, n: b[at:at + min(n, 2)], 13, c)  # noqa: E731
    sha = lambda b: hashlib.sha256(b).hexdigest()  # noqa: E731
    check("content without holes and undefined ranges", of(data, content) == sha(b"abcdefg"), of(data, content))
    check("content of a plain file", of(data, {"holes": []}) == sha(data))
    check("content that ends early", len(of(data[:9], content)) != 64)
    def of_space(fmt, given, field, value, errors=None, kind="VAL", **more):
        volume = {"format": fmt, "bytes": 1000, "space": {"size": 900, "free": 500, "by": "linux", **given}, **{f"{fmt}:{k}": v for k, v in more.items()}}
        lines = [{"fixture": "x", "volume": volume}, folder("/"), line("/a", errors=errors)]
        mine = [{"volume": {"space": {field: value}}}, *lines[1:]]
        one = block({**entry(), "class": kind})
        wrong = guide["check"](one, lines, mine)
        check(f"space {fmt} {field} {value}: as expect.judge", len(wrong) == len(expect.judge(one, lines, mine)), wrong)
        return not wrong
    geometry = {"geometry": {"logstart": 1, "logblocks": 1, "datablocks": 10, "blocksize": 100}, "ag_geometry": [{"freeblks": 4}, {"freeblks": 2}]}
    tree = {"mount_options": ["ro", "rescue=nologreplay"], "features": {"compat_ro": "0xb"}, "statfs_frsize": 10}
    for want, *how in ((True, "fat", {}, "used", 400), (False, "fat", {}, "used", 500), (False, "ntfs", {}, "free", 499), (True, "ext4", {"available": 450}, "free", 460),
                       (False, "ext4", {"available": 450}, "free", 449), (True, "ext4", {}, "used", 500), (False, "ext4", {}, "used", 501), (True, "udf", {}, "free", 7)):
        check(f"space: {how}", of_space(*how) == want)
    promised = {"promised_clusters": 2, "cluster_size": 10}
    check("space: refs, with and without what is in reserve and promised", all(of_space("refs", {"available": 450}, *x, **promised) for x in (("free", 450), ("free", 520), ("used", 380), ("used", 450))))
    check("space: refs, outside of it", not any(of_space("refs", {"available": 450}, *x, **promised) for x in (("free", 449), ("free", 521), ("used", 379), ("used", 451))))
    check("space: the groups of XFS", of_space("xfs", {}, "free", 600, **geometry) and not of_space("xfs", {}, "free", 601, **geometry))
    check("space: the realtime device of XFS", of_space("xfs", {"size": 800}, "free", 601, **geometry))
    check("space: btrfs", of_space("btrfs", {}, "free", 509, **tree) and not of_space("btrfs", {}, "free", 510, **tree) and of_space("btrfs", {}, "used", 300, **tree))
    check("space: btrfs with a log that was replayed", of_space("btrfs", {}, "free", 600, **{**tree, "mount_options": ["ro"]}))
    check("space: not of a broken disk, nor of one that was not read whole", of_space("fat", {}, "free", 1, kind="CHK") and of_space("fat", {}, "free", 1, errors={"read": "EIO"}))
    sound = [first, folder("/"), line("/a"), line("/b"), line("/c")]
    fail, null = {"path": "/a", "field": "errors", "value": {"read": "EIO"}}, {"path": "volume", "field": "label", "value": None}
    more = {**block(entry()), "right": [{"case": "X-VAL-A-001", "path": "/b", "field": "size", "value": 4}]}
    more["cases"][0]["also"] = [[fail], [null, {"path": "/b", "field": "size", "value": 5}]]
    named = {**block(entry()), "right": [{"case": "X-VAL-A-001", "path": "/b", "absent": True}, {"case": "X-VAL-A-001", "path": "/_", "line": {"type": "file", "size": 3}}]}
    named["cases"][0]["also"] = [[{"path": "/_", "absent": True}, {"path": "/k", "line": {"type": "file", "size": 3}}]]
    may = block({**entry(), "may_refuse": "why"})
    as_ = lambda *names: [*sound[:3], line("/c"), *(line(n) for n in names)]  # noqa: E731
    put = lambda b=4, a=None, label="L", c=3: [{**first, "volume": {**first["volume"], "label": label}}, folder("/"), line("/a", errors=a), line("/b", size=b), line("/c", size=c)]  # noqa: E731
    for what, b, mine, ok in (("as listed", more, put(), True), ("the first answer", more, put(a={"read": "x"}), True), ("the second", more, put(5, label=None), True), ("half of the second", more, put(5), False),
                              ("both answers of one case", more, put(5, {"read": "x"}, None), False), ("the listing's own value", more, put(3), False), ("an answer, and another error", more, put(a={"read": "x"}, c=4), False),
                              ("the corrected name", named, as_("/_"), True), ("another name", named, as_("/k"), True), ("both names", named, as_("/_", "/k"), False), ("Linux's name", named, as_("/b"), False),
                              ("refused", more, None, False), ("may be refused", may, None, True), ("may be refused, and reads", may, sound, True), ("may be refused, and is wrong", may, put(), False)):
        for only in (False, True):
            page, judged = guide["check"](b, sound, mine, only), expect.judge(b, sound, mine, only)
            check(f"also: {what}: {'passes' if ok else 'is caught'}, here and in expect.judge", (page == [], judged == []) == (ok, ok), f"{page[:3]} and {judged[:3]}")
    run("also", more, sound)
    before = copy.deepcopy(listing)
    guide["check"](block(entry()), listing, listing)
    check("the listing is left as it was", before == listing)


def sets(folder, sidecars):
    count, left = collections.Counter(), collections.Counter()
    for path in sorted(Path(folder).glob("*.manifest.json")):
        manifest = json.loads(path.read_text(encoding="utf-8"))
        if "expect" not in manifest:
            left["without expect"] += 1
            continue
        view = manifest["views"][0]
        chunks = expect.sidecar(view, [Path(folder), *sidecars]) if view["bytes"] <= LARGEST else None
        if chunks is None:
            left["listing too large" if view["bytes"] > LARGEST else "listing not found"] += 1
            continue
        listing = [json.loads(x) for x in expect.split_lines(chunks)]
        run(manifest["fixture"], manifest["expect"], listing, count)
        if chain := listing[0].get("disk", {}).get("parent_chain"):
            places = {x["file"]: x["place"] for x in manifest["images"]}
            check(f"{manifest['fixture']}: its parents by their places", guide["parent_names"](manifest, "copied", [str(Path("copied", places[x]).absolute()) for x in chain]) == chain, chain)
        count["listings", ""] += 1
    print(f"{Path(folder).name}: " + ", ".join(f"{' '.join(k).strip()} {n}" for k, n in sorted(count.items())) + (f"; left out: {dict(left)}" if left else ""))


if "--set" in sys.argv:
    sets(sys.argv[2], [Path(x) for x in sys.argv[3:]])
else:
    made_up()
print(f"test_guide: {checks} checks, {failures} failures")
sys.exit(1 if failures else 0)
