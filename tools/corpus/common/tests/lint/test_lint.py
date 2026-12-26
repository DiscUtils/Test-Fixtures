#!/usr/bin/env python3
"""Tests for lint-catalog.py: the good catalog in good/ passes; each mutation below must trigger exactly its rule.
Each test builds a throw-away repository: good/catalog/ becomes catalog/t/ and good/lists/ becomes .corpus-work/t/lists/ (the
fixture lists are not kept under a .corpus-work folder, which .gitignore leaves out).
Run: python tools/corpus/common/tests/lint/test_lint.py   (stdlib only; exit 1 on a failed expectation)"""
import json, os, shutil, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOL = HERE.parent.parent / "lint-catalog.py"
GOOD = HERE / "good"


def make_repo(tmp, lists=True):
    """catalog/t of a new repository under tmp, with the fixture lists in .corpus-work/t/lists unless lists is False"""
    repo = Path(tmp) / "r"
    shutil.copytree(GOOD / "catalog", repo / "catalog" / "t")
    if lists:
        shutil.copytree(GOOD / "lists", repo / ".corpus-work" / "t" / "lists")
    return repo / "catalog" / "t"


def run(folder, name, *flags):
    p = subprocess.run([sys.executable, "-I", str(TOOL), str(folder / name), "--verbose", *flags], capture_output=True, text=True)
    rules = sorted({line.rsplit("[", 1)[1].rstrip("]") for line in p.stdout.splitlines() if line.endswith("]")})
    return p.returncode, rules, p.stdout + p.stderr


def mutate_jsonl(text, fn):
    recs = [json.loads(l) for l in text.splitlines() if l.strip()]
    out = fn(recs)
    return "\n".join(l if isinstance(l, str) else json.dumps(l) for l in out) + "\n"


def case(i, **kw):
    def f(recs):
        recs[i].update(kw)
        for k in [k for k, v in kw.items() if v == "<del>"]:
            del recs[i][k]
        return recs
    return f


def inv_retired(**kw):
    """Retire invariant 2 (nothing may link to it, so drop the also_breaks link from invariant 1)."""
    def f(recs):
        recs[0]["break"].pop("also_breaks", None)
        recs[1].update(status="retired", **kw)
        return recs
    return f


def build_edit(**kw):
    def f(recs):
        recs[3]["build"]["edits"][0].update(kw)
        return recs
    return f


def text_edit(old, new):
    return lambda t: t.replace(old, new)


# (file, transform on text or records, flags, expected rules)
CASES = [
    ("cases.jsonl", case(0, status="done"), [], ["vocab"]),
    ("cases.jsonl", case(0, confidence="sure"), [], ["vocab"]),
    ("cases.jsonl", case(0, basis="specified"), [], ["field-unknown"]),
    ("cases.jsonl", case(0, since="v2.6"), [], ["field-unknown"]),
    ("cases.jsonl", case(0, scenario="A directory that may be empty"), [], ["hedge"]),
    ("cases.jsonl", case(0, scenario="Name `may` is quoted"), [], []),
    ("cases.jsonl", case(0, feature="T-OTHER"), [], ["id"]),
    ("cases.jsonl", case(0, expected={"reader": "mounts"}), [], ["vocab"]),
    ("cases.jsonl", case(0, expected={"reader": "reads-as-valid", "checker": "repair"}), [], ["vocab"]),
    ("cases.jsonl", case(0, expected={"reader": "reads-as-valid", "reads": 1}), [], ["field-unknown"]),
    ("cases.jsonl", case(0, build={"by": "magic"}), [], ["vocab"]),
    ("cases.jsonl", case(1, build={"by": "writer", "writer": "nobody", "options": [], "era": "latest", "how": "x"}), [], ["writer"]),
    ("cases.jsonl", case(0, build={"by": "writer", "writer": "mke2fs", "options": [], "era": "oldest", "how": "x"}), [], ["build"]),
    ("cases.jsonl", case(0, build={"by": "writer", "writer": "mke2fs", "options": [], "era": "older:nobody v1", "how": "x"}), [], ["writer"]),
    ("cases.jsonl", case(1, build={"by": "writer", "writer": "mke2fs", "options": [], "era": "latest"}), [], ["build"]),
    ("cases.jsonl", case(0, requires=[{"option": "mke2fs", "value": "x"}]), [], ["requires"]),
    ("cases.jsonl", case(0, requires=[{"free": "text"}]), [], ["requires"]),
    ("cases.jsonl", case(0, requires=[{"case": "T-DIR-999"}]), [], ["link-missing"]),
    ("cases.jsonl", case(0, requires=[{"case": "OTHER-DIR-001"}]), [], ["link-format"]),
    ("cases.jsonl", case(0, requires=[{"case": "T-INV-DIR-001"}]), [], ["link-kind"]),
    ("cases.jsonl", case(0, requires=[{"case": "T-DIR-003"}]), [], ["link-retired"]),
    ("cases.jsonl", case(0, requires=[{"case": "ref:dir/xattr"}]), [], []),
    ("cases.jsonl", case(0, requires=[{"case": "ref:dir/xattr"}]), ["--done"], ["placeholder"]),
    ("cases.jsonl", case(0, files=[{"role": "parent", "case": "T-NOPE-001"}]), [], ["link-missing"]),
    ("cases.jsonl", case(0, device={"sector_size": "4096"}), [], ["device"]),
    ("cases.jsonl", case(0, lookup=[{"name": "a"}]), [], ["lookup"]),
    ("cases.jsonl", case(0, variants=[{"setting": "s", "values": []}]), [], ["variants"]),
    ("cases.jsonl", case(0, open=[{"question": "q", "kind": "user", "unit": "u1"}]), [], []),
    ("cases.jsonl", case(0, open=[{"question": "q", "kind": "user", "unit": "u1"}]), ["--done"], ["open-entry"]),
    ("cases.jsonl", case(0, open=[{"question": "q", "kind": "maybe"}]), [], ["open"]),
    ("cases.jsonl", case(2, retired_reason="gone"), [], ["retired"]),
    ("cases.jsonl", case(2, moved_to="<del>"), [], ["retired"]),
    ("cases.jsonl", case(0, retired_reason="wrong"), [], ["retired"]),
    ("cases.jsonl", case(0, confidence="sourced", pointers=[]), [], ["pointer-missing"]),
    ("cases.jsonl", case(1, confidence="hypothesis", pointers=[]), [], []),
    ("cases.jsonl", case(1, supersedes=["T-DIR-001"]), [], ["supersedes"]),
    ("cases.jsonl", case(0, expected={"reader": "reads-as-valid", "observed": {"reader": "refuses"}}), [], []),
    ("cases.jsonl", case(0, expected={"reader": "reads-as-valid", "observed": "refused"}), [], ["field-type"]),
    ("cases.jsonl", lambda recs: (recs[3]["build"].update(checksum="recomputed"), recs)[1], [], ["checksum"]),
    ("cases.jsonl", lambda recs: (recs[3]["build"].update(checksum="leave-stale"), recs)[1], [], []),
    # record-format version 1
    ("cases.jsonl", lambda recs: (recs[3]["build"].pop("checksum"), recs)[1], [], ["checksum"]),                  # A6
    ("cases.jsonl", lambda recs: (recs[1]["build"][0].update(checksum="none: no csum"), recs)[1], [], ["checksum"]),
    ("cases.jsonl", case(0, expected={"reader": "not-detected"}), [], ["word-by-file"]),                           # A3
    ("cases.jsonl", case(0, expected={"reader": "reads-as-valid", "checker": "not-detected"}), [], ["word-by-file"]),
    ("cases.jsonl", case(2, expected={"reader": "not-detected"}), [], []),                                         # retired: not checked
    ("cases.jsonl", case(2, variants=[{"setting": "hash signedness", "values": ["a", "b"]}]), [], []),
    ("cases.jsonl", lambda recs: (recs[0]["build"].update(era="latest"), recs)[1], [], ["past-form"]),            # A4: superseded_by
    ("cases.jsonl", lambda recs: (recs[1]["build"].reverse(), recs[1]["build"].append(
        {"by": "writer", "writer": "ext4 driver", "options": [], "era": "latest", "how": "x"}), recs)[-1], [], ["past-form"]),
    ("cases.jsonl", lambda recs: (recs[3].update(scenario="Past form: resize leftovers", build=[recs[3]["build"],
        {"by": "writer", "writer": "ext4 driver", "options": [], "era": "latest", "how": "x"}]), recs)[1], [], ["past-form"]),
    ("cases.jsonl", case(0, variants=[{"setting": "hash signedness", "values": ["a", "b"]}]), [], ["variants"]),     # machine-readable
    ("cases.jsonl", case(0, variants=[{"setting": "mke2fs:-I", "prose": "x", "values": ["256"]}]), [], ["variants"]),
    ("cases.jsonl", case(0, variants=[{"setting": "mke2fs:-I", "values": ["256", "512"]}]), [], []),
    ("cases.jsonl", case(0, variants=[{"see": "leaf layout", "values": ["one leaf (this case)", "two leaves (EXT4-EXTENTS-005)"]}]), [], []),
    ("cases.jsonl", case(0, variants=[{"prose": "leaf layout", "values": ["one leaf (this case)", "two (EXT4-EXTENTS-005)"]}]), [], ["variants"]),
    ("cases.jsonl", case(0, variants=[{"prose": "hash", "values": ["signed", "unsigned (see EXT4-DIR-024)"]}]), [], []),
    ("cases.jsonl", case(0, variants=[{"see": "x", "setting": "mke2fs:-I", "values": ["256"]}]), [], ["variants"]),
    ("cases.jsonl", case(0, variants=[{"setting": "mke2fs:-O", "values": ["dir_index", "^dir_index"]}]), [], ["varied-pinned"]),  # B4
    ("cases.jsonl", case(0, variants=[{"setting": "mke2fs:-O", "values": ["metadata_csum", "^metadata_csum"]}]), [], []),
    ("cases.jsonl", case(0, variants=[{"setting": "mke2fs:-O", "values": ["dir_index", "extent"]}]), [], ["varied-pinned"]),
    ("cases.jsonl", case(0, variants=[{"setting": "mount", "values": ["noacl", "acl"]}], requires=[{"mount": "noacl"}]), [], ["varied-pinned"]),
    ("cases.jsonl", case(0, variants=[{"setting": "mount", "values": ["data=journal", "data=ordered"]}],      # mount by name before =
                         requires=[{"mount": "data=writeback"}]), [], ["varied-pinned"]),
    ("cases.jsonl", case(0, variants=[{"setting": "mount", "values": ["data=journal", "data=ordered"]}],
                         requires=[{"mount": "noacl"}]), [], []),
    ("cases.jsonl", case(0, requires=[{"option": "mke2fs:-O", "value": "a,b"}]), [], ["requires-token"]),            # B3, C3
    ("cases.jsonl", case(0, requires=[{"mount": "rw"}]), [], ["requires-token"]),
    ("cases.jsonl", case(0, requires=[{"mount": "ro,noacl"}]), [], ["requires-token"]),
    ("cases.jsonl", case(0, requires=[{"option": "mke2fs:MKE2FS_FIRST_META_BG", "value": "1"}]), [], ["requires-token"]),
    ("cases.jsonl", case(0, requires=[{"option": "mke2fs:env", "value": "MKE2FS_FIRST_META_BG=1"}]), [], []),
    ("cases.jsonl", case(0, requires=[{"option": "mke2fs.conf:default_mntopts", "value": "acl"}, {"mount": "ro"}]), [], []),
    ("cases.jsonl", case(1, requires=[{"case": "T-DIR-001"}]), [], ["base-in-requires"]),                         # B5
    ("cases.jsonl", lambda recs: (recs[1]["build"][0].update(requires=[{"case": "T-DIR-001"}]), recs)[1], [], ["base-in-requires"]),
    ("cases.jsonl", case(0, excludes=[{"option": "mke2fs:-L", "value": "*"}]), [], []),
    ("invariants.jsonl", lambda recs: (recs[0]["break"].update(checksum="stale: not recomputed"), recs)[1], [], ["checksum"]),
    ("invariants.jsonl", lambda recs: (recs[1]["break"].pop("checksum"), recs)[1], [], ["checksum"]),
    ("invariants.jsonl", case(0, expected={"reader": [{"action": "reads-as-valid"}]}), [], ["word-by-file"]),
    ("invariants.jsonl", case(0, expected={"reader": [{"action": "not-detected"}], "checker": [{"tool": "e2fsck", "action": "no-change"}]}),
     [], ["word-by-file"]),
    ("invariants.jsonl", case(0, expected={"reader": [{"action": "reads-as-valid"}]}, **{"break": "<del>"}), [], ["word-by-file"]),  # no break yet
    ("invariants.jsonl", lambda recs: (recs[0].update(**{"break": [recs[0]["break"], recs[1]["break"]]}), recs)[1], [], ["break"]),  # B6
    ("invariants.jsonl", lambda recs: (recs[0].update(**{"break": [dict(recs[0]["break"], exercises=["read"]),
                                                                   dict(recs[1]["break"], exercises=["PR_2"])]}), recs)[1], [], []),
    ("invariants.jsonl", lambda recs: (recs[0].update(**{"break": [dict(recs[0]["break"], exercises=[])]}), recs)[1], [], ["break"]),
    ("invariants.jsonl", lambda recs: (recs[0].update(**{"break": [dict(recs[0]["break"], exercises=["mount"]),
                                                                   dict(recs[1]["break"], exercises=["PR_2"])]}), recs)[1], [], ["break"]),
    # record-format version 2
    ("cases.jsonl", case(0, expected={"reader": "refuse-mount"}), [], ["reader-word"]),                           # SI-024
    ("invariants.jsonl", case(0, expected={"reader": [{"path": "attach", "action": "refuses"}]}), [], []),
    ("invariants.jsonl", case(0, expected={"reader": [{"path": "read", "action": "remount-ro"}]}), [], ["reader-word"]),
    ("invariants.jsonl", lambda recs: (recs[0].update(**{"break": [recs[0]["break"], dict(recs[1]["break"], exercises=["read"])]}),
        recs[0].update(expected={"reader": [{"path": "read", "action": "error-on-access", "element": 1}]}), recs)[-1], [], ["break"]),
    ("invariants.jsonl", case(0, expected={"reader": [{"path": "read", "action": "error-on-access", "element": 0}]}), [], ["expected"]),
    ("rules.md", text_edit("**Record format:** version 5. ", ""), [], ["rules-version"]),
    ("rules.md", text_edit("version 5. **Changes", "version 4. **Changes"), [], ["rules-version"]),   # one behind the current
    ("rules.md", text_edit("version 5. **Changes", "version 6. **Changes"), [], ["rules-version"]),   # newer than the lint knows
    ("cases.jsonl", case(0, area="<del>"), ["--done"], ["field-missing"]),
    ("cases.jsonl", case(0, area="<del>"), [], []),
    ("cases.jsonl", case(1, interacts_with=["T-DIR-001", "T-DIR-001"]), [], ["link-dup"]),
    ("cases.jsonl", case(1, interacts_with=["T-DIR-002"]), [], ["link-self", "symmetric"]),
    ("cases.jsonl", case(1, interacts_with=["T-OPS-001"]), [], ["symmetric"]),
    ("cases.jsonl", case(1, supersedes=None), [], ["supersedes"]),
    ("cases.jsonl", case(3, status="proven"), ["--proved"], ["proved"]),
    ("cases.jsonl", case(1, status="hypothesis"), ["--proved"], ["proved"]),
    ("cases.jsonl", build_edit(offset="0x10"), [], ["field-edit-int"]),
    ("cases.jsonl", build_edit(size=2.5), [], ["field-edit-int"]),
    ("cases.jsonl", build_edit(size=0), [], ["field-edit-int"]),
    ("cases.jsonl", build_edit(extra=1), [], ["field-unknown"]),
    ("cases.jsonl", build_edit(structure=""), [], ["field-edit"]),
    ("cases.jsonl", lambda recs: recs + [recs[0]], [], ["id-dup", "sort"]),
    ("cases.jsonl", lambda recs: [recs[1], recs[0]] + recs[2:], [], ["sort"]),
    ("cases.jsonl", lambda recs: recs + ["not json", "[1, 2]"], [], ["json"]),
    ("invariants.jsonl", case(0, rule=1), [], ["field-type"]),
    ("invariants.jsonl", lambda recs: [recs[1], recs[0]], [], ["sort"]),
    ("invariants.jsonl", case(0, expected={"reader": [{"action": "unobserved"}], "observed": {"x": 1}}), [], []),
    ("invariants.jsonl", case(0, expected={"reader": [{"action": "mounts"}]}), [], ["vocab"]),
    ("invariants.jsonl", case(0, expected={"reader": [{"path": "boot", "action": "unobserved"}]}), [], ["vocab"]),
    ("invariants.jsonl", case(0, expected={"reader": [{"action": "unobserved"}], "checker": [{"action": "abort"}]}), [], ["expected"]),
    ("invariants.jsonl", case(0, expected={"reader": []}), ["--done"], ["expected"]),
    ("invariants.jsonl", case(0, **{"class": "strict"}), [], ["field-unknown"]),
    ("invariants.jsonl", lambda recs: (recs[0]["break"]["edits"][0].update(offset="4"), recs)[1], [], ["field-edit-int"]),
    ("invariants.jsonl", lambda recs: (recs[0]["break"].update(also_breaks=["T-INV-DIR-009"]), recs)[1], [], ["link-missing"]),
    ("invariants.jsonl", lambda recs: (recs[0]["break"].update(base="T-NOPE-001"), recs)[1], [], ["link-missing"]),
    ("invariants.jsonl", case(0, applies_to_cases=["T-DIR-003"]), [], ["link-retired"]),
    ("invariants.jsonl", case(0, open=[{"question": "q", "kind": "dispute", "unit": "u"}]), ["--done"], ["open-entry"]),
    ("writer-recipes.jsonl", case(0, forms=["T-DIR-777"]), [], ["link-missing"]),
    ("writer-recipes.jsonl", case(0, writer="nobody"), [], ["writer"]),
    ("ledger.jsonl", case(0, recorded_as="maybe"), [], ["vocab"]),
    ("ledger.jsonl", case(0, migration="soon"), [], ["vocab"]),
    ("ledger.jsonl", case(0, extra="x"), [], ["field-unknown"]),
    ("ledger.jsonl", case(0, at=["v6.2"]), [], ["field-unknown"]),
    ("ledger.jsonl", case(0, past_form_readable_by_latest="yes"), [], ["field-unknown"]),
    ("ledger.jsonl", case(0, cases=["T-DIR-404"]), [], ["link-missing"]),
    ("ledger.jsonl", case(0, notes="<del>"), [], ["field-missing"]),
    ("ledger.jsonl", case(0, recorded_as="none"), [], ["ledger"]),
    ("ledger.jsonl", lambda recs: recs + [dict(recs[0], id="T-V-002")], [], ["ledger"]),
    ("ledger.jsonl", case(0, cases=["T-DIR-001"]), ["--done"], ["ledger"]),
    ("sources.json", text_edit('"reference-writer", "era": "v2.6.28"', '"boss", "era": "v2.6.28"'), [], ["vocab"]),
    ("sources.json", text_edit('"writers": [', '"writers": [{"writer": "mke2fs", "option": "-O", "role": "reference-writer", '
                                               '"era": "v1", "pointer": "p"}, '), [], ["id-dup"]),
    ("sources.json", text_edit('"role": "foreign-creator"', '"kind": "foreign-creator"'), [], ["sources"]),
    ("sources.json", text_edit("foreign-creator", "foreign"), [], ["vocab"]),
    ("sources.json", text_edit('"era": "v3.0"', '"era": ""'), [], ["field-missing"]),
    ("sources.json", text_edit('"pointer": "quota/quotacheck.c:1"', '"pointer": ""'), ["--done"], ["field-missing"]),
    ("sources.json", text_edit('"pointer": "quota/quotacheck.c:1"', '"pointer": ""'), [], []),
    ("cases.jsonl", case(1, build={"by": "writer", "writer": "quotacheck", "options": [], "era": "latest", "how": "x"}), [], []),
    ("variation.tsv", lambda t: t + "directory\tordering\tsorted\tcase\tx\tT-DIR-404\n", [], ["link-missing", "variation"]),
    ("variation.tsv", text_edit("zero entries\tcase\text4 driver\tT-DIR-001", "zero entries\tcase\text4 driver\t"), [], ["variation"]),
    ("variation.tsv", text_edit("T-DIR-002,T-DIR-001", "T-DIR-003"), [], ["link-retired"]),
    ("variation.tsv", text_edit("T-INV-DIR-001", "T-DIR-002"), [], ["link-kind"]),
    ("variation.tsv", text_edit("typical: one block", "one block"), [], ["variation"]),
    ("variation.tsv", text_edit("zero entries", "typical: zero"), [], ["variation"]),
    ("variation.tsv", text_edit("nothing varies here", "not considered"), [], ["variation"]),
    ("variation.tsv", lambda t: "\n".join(l for l in t.splitlines() if "ordering" not in l) + "\n", [], ["variation"]),
    ("variation.tsv", text_edit("\tredundancy\t", "\tredundant\t"), [], ["variation", "vocab"]),
    ("variation.tsv", text_edit("\tcase\text4 driver\tT-DIR-001\n", "\tmaybe\text4 driver\tT-DIR-001\n"), [], ["vocab"]),
    ("variation.tsv", lambda t: t + "x\ty\n", [], ["tsv-row"]),
    ("variation.tsv", text_edit("members\tdx_countlimit", "members\tother_struct"), ["--done"], ["variation"]),
    ("variation.tsv", text_edit("members\tdx_countlimit", "members\tother_struct"), [], []),
    ("variation.tsv", lambda t: t.replace("directory", "dir2") + "\n".join(t.splitlines()[1:]) + "\n", ["--done"], ["variation"]),
    ("variation.tsv", text_edit("struct anchors\t", "struct anchors\tT-DIR-001"), [], ["variation"]),
    ("map.tsv", lambda t: t + "enums\tZ|g|1\tT-DIR-404\t\n", [], ["link-missing"]),
    ("map.tsv", lambda t: t.replace("list\tkey", "list\titem"), [], ["tsv-header"]),
    ("map.tsv", lambda t: t.replace("T-INV-DIR-001", "T-DIR-001"), [], ["link-kind"]),     # an invariant list names invariants
    ("map.tsv", text_edit("0x0002\tT-DIR-001", "0x0002\tT-INV-DIR-001"), [], []),          # an on-disk list may name either
    ("map.tsv", lambda t: t.replace("message only", ""), [], ["map"]),
    ("map.tsv", lambda t: t.replace("runtime only", ""), [], ["map"]),
    ("map.tsv", lambda t: t + "struct-fields-ext4\tEXT4_BG_X|bg_flags|0x0002\tT-DIR-002\t\n", [], ["id-dup"]),
    ("sources.json", lambda t: t.replace('"git"', '"svn"'), [], ["vocab"]),
    ("sources.json", lambda t: t.replace('"reference-writer"', '"writer"'), [], ["vocab"]),
    ("sources.json", lambda t: t.replace('"name": "linux", "class"', '"name": "bsd", "class"'), [], ["sources"]),
    ("sources.json", lambda t: t.replace(', "commit": "abc"', ""), ["--done"], ["sources"]),
    ("sources.json", lambda t: t.replace(', "commit": "abc"', ""), [], []),
    # retirement links: duplicate keeps the same kind; moved-to-invariant / moved-to-case cross over; out-of-scope names a recipe or nothing
    ("cases.jsonl", case(2, moved_to="T-INV-DIR-001"), [], ["link-kind"]),
    ("cases.jsonl", case(2, moved_to="T-R-001"), [], ["link-kind"]),
    ("cases.jsonl", case(2, moved_to="T-DIR-777"), [], ["link-missing"]),
    ("cases.jsonl", case(2, retired_reason="moved-to-invariant", moved_to="T-INV-DIR-001"), [], []),
    ("cases.jsonl", case(2, retired_reason="moved-to-invariant", moved_to="T-DIR-001"), [], ["link-kind"]),
    ("cases.jsonl", case(2, retired_reason="moved-to-case", moved_to="T-DIR-001"), [], ["retired"]),
    ("cases.jsonl", case(2, retired_reason="out-of-scope", moved_to="T-R-001"), [], []),
    ("cases.jsonl", case(2, retired_reason="out-of-scope", moved_to="<del>"), [], []),
    ("cases.jsonl", case(2, retired_reason="out-of-scope", moved_to="T-DIR-001"), [], ["link-kind"]),
    ("cases.jsonl", case(2, retired_reason="out-of-scope", moved_to="T-R-009"), [], ["link-missing"]),
    ("invariants.jsonl", inv_retired(retired_reason="duplicate", moved_to="T-INV-DIR-001"), [], []),
    ("invariants.jsonl", inv_retired(retired_reason="duplicate", moved_to="T-DIR-001"), [], ["link-kind"]),
    ("invariants.jsonl", inv_retired(retired_reason="duplicate", moved_to="T-INV-DIR-009"), [], ["link-missing"]),
    ("invariants.jsonl", inv_retired(retired_reason="duplicate"), [], ["retired"]),
    ("invariants.jsonl", inv_retired(retired_reason="moved-to-case", moved_to="T-DIR-001"), [], []),
    ("invariants.jsonl", inv_retired(retired_reason="moved-to-case", moved_to="T-INV-DIR-001"), [], ["link-kind"]),
    ("invariants.jsonl", inv_retired(retired_reason="out-of-scope", moved_to="T-R-001"), [], []),
    ("invariants.jsonl", inv_retired(retired_reason="out-of-scope"), [], []),
    ("invariants.jsonl", inv_retired(retired_reason="out-of-scope", moved_to="T-DIR-001"), [], ["link-kind"]),
    ("writer-recipes.jsonl", case(0, status="retired", retired_reason="out-of-scope", moved_to="T-DIR-001"), [], ["link-kind"]),
    # writers: optional via (prose) and paths (source paths)
    ("sources.json", text_edit('"via": "through the quota library"', '"via": ""'), [], ["sources"]),
    ("sources.json", text_edit('"paths": ["quota/quotacheck.c"]', '"paths": "quota/quotacheck.c"'), [], ["sources"]),
    ("sources.json", text_edit('"via": "through the quota library"', '"through": "the quota library"'), [], ["sources"]),
    # README.md: the sections of conventions section 1 in order; Features names exactly the prefixes and areas in use
    ("README.md", text_edit("- `T-OPS` (ops): operations.\n", ""), [], ["readme"]),
    ("README.md", text_edit("- `T-OPS` (ops): operations.\n", "- `T-OPS` (ops): operations.\n- `T-XA` (xattr): attributes.\n"), [],
     ["readme"]),
    ("README.md", text_edit("## Known gaps", "## Gaps"), [], ["readme"]),
    ("README.md", text_edit("## State\n\n4 cases, 2 invariants.\n\n## Known gaps", "## Known gaps\n\nNone.\n\n## State"), [], ["readme"]),
]


def main():
    failures, checks = 0, 0
    good_files = ("cases.jsonl", "invariants.jsonl", "writer-recipes.jsonl", "ledger.jsonl", "variation.tsv", "map.tsv", "sources.json",
                  "README.md", "rules.md")
    with tempfile.TemporaryDirectory() as tmp:
        folder = make_repo(tmp)
        for name in good_files:
            checks += 1
            code, rules, out = run(folder, name, "--done")
            if code != 0:
                failures += 1
                print(f"FAIL good/{name} --done reported: {out}")
    # without the lists (not yet extracted) the checks that need them are skipped, not failed
    with tempfile.TemporaryDirectory() as tmp:
        folder = make_repo(tmp, lists=False)
        path = folder / "map.tsv"
        path.write_text(path.read_text(encoding="utf-8").replace("T-INV-DIR-001", "T-DIR-001"), encoding="utf-8")
        for name in ("variation.tsv", "map.tsv"):
            checks += 1
            code, rules, out = run(folder, name, "--done")
            if code != 0 or (name == "variation.tsv" and "run the extract scripts first" not in out):
                failures += 1
                print(f"FAIL {name} --done without lists: {out}")
    for n, (name, fn, flags, expect) in enumerate(CASES):
        with tempfile.TemporaryDirectory() as tmp:
            folder = make_repo(tmp)
            path = folder / name
            text = path.read_text(encoding="utf-8")
            path.write_text(mutate_jsonl(text, fn) if name.endswith(".jsonl") else fn(text), encoding="utf-8")
            code, rules, out = run(folder, name, *flags)
            if rules != sorted(expect) or (code == 0) != (not expect):
                failures += 1
                print(f"FAIL #{n} {name} {flags}: expected {expect}, got {rules} (exit {code})\n{out}")
    # out-of-scope pointing at a well-formed recipe ID while writer-recipes.jsonl is absent: accepted, not resolvable
    with tempfile.TemporaryDirectory() as tmp:
        folder = make_repo(tmp)
        (folder / "writer-recipes.jsonl").unlink()
        path = folder / "cases.jsonl"
        path.write_text(mutate_jsonl(path.read_text(encoding="utf-8"), case(2, retired_reason="out-of-scope", moved_to="T-R-001")),
                        encoding="utf-8")
        code, rules, out = run(folder, "cases.jsonl")
        if code != 0:
            failures += 1
            print("FAIL out-of-scope recipe without writer-recipes.jsonl", rules, out)
    # keys.tsv and locators.tsv (record-format version 2): checked against only when present
    with tempfile.TemporaryDirectory() as tmp:
        folder = make_repo(tmp)
        (folder / "keys.tsv").write_text("key\ttool\tkind\tpointer\nmke2fs:-O\tmke2fs\toption\tmke2fs.c:1\n", encoding="utf-8")
        (folder / "locators.tsv").write_text("structure\tsize\tlocator\tkind\tpointer\ndx_countlimit\t8\tx\tfield\ta.c:1\n"
                                             "s\t\tx\tfield\ta.c:1\ne\t8\tx\tfield\ta.c:1\n", encoding="utf-8")
        for name, fn, expect in (("cases.jsonl", case(0), []),
                                 ("cases.jsonl", case(0, requires=[{"option": "mke2fs:-X", "value": "1"}]), ["option-key"]),
                                 ("cases.jsonl", case(0, variants=[{"setting": "mke2fs:-I", "values": ["256", "512"]}]), ["option-key"]),
                                 ("cases.jsonl", build_edit(structure="t of group 3"), ["locator"]),
                                 ("cases.jsonl", build_edit(structure="s of group 3"), []),
                                 ("invariants.jsonl", lambda recs: (recs[0]["break"]["edits"][0].update(size=4), recs)[1], []),
                                 ("invariants.jsonl", lambda recs: (recs[0]["break"]["edits"][0].update(offset=7), recs)[1], ["locator"])):
            checks += 1
            path = folder / name
            saved = path.read_text(encoding="utf-8")
            path.write_text(mutate_jsonl(saved, fn), encoding="utf-8")
            code, rules, out = run(folder, name)
            path.write_text(saved, encoding="utf-8")
            if rules != expect:
                failures += 1
                print("FAIL keys/locators", name, expect, rules, out)
    # STRUCT_COLUMN: a format whose struct-field lists name the structure in `item` and the field in `group`
    with tempfile.TemporaryDirectory() as tmp:
        folder = make_repo(tmp)
        anchors = folder.parents[1] / ".corpus-work" / "t" / "lists" / "on-disk" / "struct-fields-ext4.tsv"
        rows = [l.split("\t") for l in anchors.read_text(encoding="utf-8").splitlines()]
        for r in rows[1:]:
            if ":" in r[2]:
                r[0], r[1] = r[1], "linux:" + r[0].split(".")[1]
        anchors.write_text("\n".join("\t".join(r) for r in rows) + "\n", encoding="utf-8")
        plugin = Path(tmp) / "skills" / "corpus-t" / "scripts" / "plugin.py"
        plugin.parent.mkdir(parents=True)
        os.environ["CORPUS_PLUGINS"] = str(Path(tmp) / "skills")
        try:
            for text, ok, expect in (("", False, ["variation"]), ('STRUCT_COLUMN = "group"\n', False, ["variation"]),
                                     ('STRUCT_COLUMN = "item"\n', True, []), ('STRUCT_COLUMN = "value"\n', False, [])):
                checks += 1
                plugin.write_text(text, encoding="utf-8")
                code, rules, out = run(folder, "variation.tsv", "--done")
                if (code == 0) != ok or rules != expect or "Traceback" in out:
                    failures += 1
                    print("FAIL STRUCT_COLUMN", repr(text), expect, rules, code, out)
        finally:
            del os.environ["CORPUS_PLUGINS"]
    # default output: no per-problem lines, one summary line, the problems in the report file
    with tempfile.TemporaryDirectory() as tmp:
        folder = make_repo(tmp)
        path = folder / "cases.jsonl"
        path.write_text(mutate_jsonl(path.read_text(encoding="utf-8"), case(0, status="bogus")), encoding="utf-8")
        rep = Path(tmp) / "rep.txt"
        p = subprocess.run([sys.executable, "-I", str(TOOL), str(path), "--report", str(rep)], capture_output=True, text=True)
        checks += 1
        if p.returncode != 1 or p.stdout or len((p.stdout + p.stderr).splitlines()) != 1 or not rep.is_file() \
                or not rep.read_text(encoding="utf-8").strip():
            failures += 1
            print("FAIL default output is not one line with a report file:", p.stdout, p.stderr)
    # --fix-symmetric
    with tempfile.TemporaryDirectory() as tmp:
        folder = make_repo(tmp)
        path = folder / "cases.jsonl"
        recs =[json.loads(l) for l in path.read_text(encoding="utf-8").splitlines()]
        recs[1]["interacts_with"] = ["T-DIR-001", "T-OPS-001"]
        recs[0]["superseded_by"] = None
        path.write_text("\n".join(json.dumps(r) for r in recs) + "\n", encoding="utf-8")
        before = run(folder, "cases.jsonl")
        fixed = run(folder, "cases.jsonl", "--fix-symmetric")
        after = run(folder, "cases.jsonl")
        got = {r["id"]: r for r in map(json.loads, path.read_text(encoding="utf-8").splitlines())}
        if not (before[0] == 1 and fixed[0] == 0 and after[0] == 0 and "T-DIR-002" in got["T-OPS-001"]["interacts_with"]
                and got["T-DIR-001"]["superseded_by"] == "T-DIR-002"):
            failures += 1
            print("FAIL --fix-symmetric", before, fixed, after)
    print(f"{checks + len(CASES) + 2} checks, {failures} failure(s)")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
