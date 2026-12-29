#!/usr/bin/env python3
"""Observe (corpus-build section 4, fixture.md section 7): observe a built fixture with the origin driver in the build VM and the
format's dump and checker tools on the host, on copies, and write its view, dump, tally, manifest and observation.

Usage (in WSL as root):
    python3 tools/corpus/phase2/observe.py <slug>... [--packing FILE] [--work /root/corpus-observe] [--no-validate]

More than one slug share a VM (batch.py), except a design with "alone": true.

The format is the slug's first part (formats.py: its plug-in); --packing defaults to catalog/<fs>/packing.json (variant values).
Reads <slug>-img0.vhdx from the image store (fixturelib.image_dir) and images/<fs>/<slug>.build.json (the cases its log introduces,
and the options and type of its first mount). The disk is unpacked sparsely from its VHDX once (fixturelib.unpack_image, under --work:
on XFS for a disk above 16 TiB) and every run works on its own sparse copy of that raw disk; the store file is hashed before and
after. The fixture's other disks (<slug>-img1.vhdx, ...) go with it into every copy, each with its role (tally.sibling_role). The
fixture's content seed is its slug, or the word of its shared base (build.py).
A fixture that shares another fixture's image (its manifest, from new-fixture.py --shares, names the owner's file) reads that
image; the content seed is then the owner's, the owner's log gives the mount options, and proofs run only where the owner's did.
When images/<fs>/<slug>.keys.json exists, every VM mount (view, reader run, the view after the checker) adds its keys right after
mounting (vmjob.py --keys, fsop.add_keys), and the manifest's view entry names the keys file (`keys`).
  view     copy v, in the build VM (vmjob.py view): opened with the format's view_options by the pinned kernel; per entry and for the
           volume the driver's values (vmjob.py, and the format's entry_values and volume_values). These are the `reader` keys, the
           only keys of the view. It is <slug>.view.jsonl, but for a volume with a log to replay (next).
  replay   when the format's replayed_options gives options for this volume's facts (a log to replay), the fixture's view is that of a
           fresh copy opened with those options, which let the driver recover the volume: what a correct reader shows. It leaves out
           what that run alone gave (formats.without_run_values), and the checker word compares with it, since a repair starts with
           the same recovery. The view of copy v, the volume as it lies, is then internal: the oracle and the tally's names use it.
  dump     copy a, on the host: the format's `dump`, raw, TZ=UTC: <slug>.dump.txt.
  tally    tools/corpus/common/tally.py on the image: the facts (tally_<fs>.py, the only parser of dump output) and the cases, with
           per case the proof's results (`proof`: the dump lines it printed, its `# view-fields`) and the packing's variant values.
  oracle   every value both the view and the tally's facts report is compared (the format's `oracle`; rules.md section 8 names the
           pairs); a difference is a disagreement. A value whose dump rendering contradicts its own raw field (the tally finds
           those) goes to dump_self_inconsistent with its cause.
  proofs   catalog/<fs>/proofs/<CASE-ID>.sh on copy a, for `subject` and `control`. A volume case (no `subject` in the view: the
           volume carries the form) has no control object; when the checker repaired copy c, the proof's run on copy c is its control
           (`proof.control_from: "checked"`), so the proof must tell the state the checker undid from the subject's.
  reader   copy b, in the build VM (vmjob.py read): opened with the build's mount options; everything in each case's folder read
           (vmjob.read_subject); the VM's kernel log
           decides warn-continue (rules.md section 3). A case without a /cases/<ID>: when the build made one, the volume lost it
           (error-on-access); when it never did, an error of ours, or with CASE_FOLDERS False a state of the volume, whose word is
           the mount's own. When a word of several cases is not reads-as-valid, or the kernel log has a problem line, one case may
           have done it to all: each is read again in a boot of its own, on a fresh copy, and those words count.
           A refused read-write open is tried once more with `ro`: when that works, or the volume comes up read-only by itself, the
           word is read-only-only (goes-read-only: read-only only after the access, ext4's emergency state too). A volume the driver shut
           down during the read (XFS) is error-on-access: nothing after it can be read. A case's own worse word stands, and a warning
           is kept: `also` names the other words that hold. `read_write_open` says what refused, kernel_log.read_write its lines.
           An open refused both ways stops observe unless the design (`"refuses": true`) or a case's `expected` says so
           (refusal_expected). What the design's `"context"` names in a case's folder ({case: {name: reason}}) is read last and has no say
           in the case's word; its kernel lines are kernel_log.context. An object of the view in a case's folder that the run did not
           read is `unread`, and unexpected. One case has 60 seconds, or $CORPUS_CASE_LIMIT.
           When the kernel does not come back from the open or an access, or crashes in it, the word is `hangs` or `crashes`
           (envlib.run_watched), and the case's `stuck` says where. A folder whose list goes round is `hangs` too (`kind`: `without-end`). The view goes on without
           such an access (an error of the object: HANGS, CRASHES); at the open, the view is the volume line alone, its `state` the word. The
           observation's `stuck` has each of them. Such a word needs the catalog's own (`unexpected`), and of a case (no invariant: a valid
           form) the design's `accepted` with its reason too.
  checker  copy c: the format's `check` on the host (rules.md section 3), and the reader keys of the view after it (in the VM) diffed
           with the view before on the case's lines (case_lines: under /cases/<CASE-ID>/). A format without a checker gives no `checker` word.
  others   the format's `other_readers` on copy a: their exit and output, ungraded, in the observation (`other_readers`).
           dump, check and other_readers run in the build VM instead when the format's IN_VM names them: check on copy c, the two
           others on copies of their own (d, o), each boot's driver warnings in the observation's kernel_log.
           Those of the view after the repair are its `checked`.
Writes images/<fs>/<slug>.view.jsonl, .dump.txt, .tally.json, .manifest.json (the index: no cases, no machine names, no times; its
dependencies the external tools, which a view's `driver` and a dump's `tool` name) and .corpus-work/<fs>/observe/<slug>.observation.json,
and .corpus-work/<fs>/observe/<slug>.registry.md: the registry rows (rules.md section 8) of every scoped key in the view. As its
last step it validates the files it wrote against their schemas (fixturelib.validate_written); --no-validate leaves that to the
caller that validates them with the rest (regen-fixture.py).

Prints one line. Exit 0 when observed, 1 when a step failed, 2 when it could not run.
"""
import argparse
import datetime
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import batch  # noqa: E402
import contents  # noqa: E402
import envlib as el  # noqa: E402
import exposes  # noqa: E402
import undamaged  # noqa: E402
import formats  # noqa: E402
sys.path.insert(0, str(el.COMMON))
import compare as cmp  # noqa: E402
import expect  # noqa: E402
import fixturelib as fl  # noqa: E402
import replay as rp  # noqa: E402
import tally as tl  # noqa: E402

KEY_ORDER = ["path", "name_raw", "type", "entry_type", "size", "mode_octal", "owner", "nlink", "object", "mtime", "atime", "ctime",
             "btime", "xattrs", "target", "target_raw", "content", "content_prefix",
             "category", "errors"]

# The registry text of the view's scoped keys the engine gives (rules.md section 8), by the key without its `<fs>:`:
# (meaning, kind, encoding, source). A format's own keys, and other words for these, are in its REGISTRY.
REGISTRY = {
    "statx_attributes": ("Entry: statx stx_attributes (masked by stx_attributes_mask)", "named", "list of STATX_ATTR_* names, lowercase", "reader"),
    "blocks": ("Entry: statx stx_blocks", "number", "512-byte units", "reader"),
    "blksize": ("Entry: statx stx_blksize", "number", "bytes", "reader"),
    "rdev": ("Entry: statx rdev major and minor, for a device node; null otherwise", "number", "[major, minor]", "reader"),
    "flags": ("Entry: FS_IOC_GETFLAGS; file and dir only, null otherwise", "named", "list of FS_*_FL names without prefix and suffix, lowercase; unknown_0x<bit>", "reader"),
    "generation": ("Entry: FS_IOC_GETVERSION; file and dir only", "number", "u32", "reader"),
    "xflags": ("Entry: FS_IOC_FSGETXATTR fsx_xflags; file and dir only", "named", "list of FS_XFLAG_* names, lowercase", "reader"),
    "projid": ("Entry: FS_IOC_FSGETXATTR fsx_projid; file and dir only", "number", "u32", "reader"),
    "fsx_extsize": ("Entry: FS_IOC_FSGETXATTR fsx_extsize; file and dir only", "number", "bytes", "reader"),
    "fsx_nextents": ("Entry: FS_IOC_FSGETXATTR fsx_nextents; file and dir only", "number", "count", "reader"),
    "fsx_cowextsize": ("Entry: FS_IOC_FSGETXATTR fsx_cowextsize; file and dir only", "number", "bytes", "reader"),
    "fiemap": ("Entry: FS_IOC_FIEMAP of the data; file and dir only", "object", "list of {logical, physical, length} in bytes with flags (FIEMAP_EXTENT_* names, lowercase)", "reader"),
    "fiemap_xattr": ("Entry: FS_IOC_FIEMAP with FIEMAP_FLAG_XATTR (the xattr storage); file and dir only", "object", "as the key fiemap", "reader"),
    "label_error": ("Volume: the error that ioctl FS_IOC_GETFSLABEL ends with, only when it does", "named", "errno name", "reader"),
    "statfs_bsize": ("Volume: statfs f_bsize", "number", "bytes", "reader"),
    "statfs_frsize": ("Volume: statfs f_frsize", "number", "bytes", "reader"),
    "statfs_blocks": ("Volume: statfs f_blocks", "number", "blocks", "reader"),
    "statfs_bfree": ("Volume: statfs f_bfree", "number", "blocks", "reader"),
    "statfs_bavail": ("Volume: statfs f_bavail", "number", "blocks", "reader"),
    "statfs_files": ("Volume: statfs f_files", "number", "inodes", "reader"),
    "statfs_ffree": ("Volume: statfs f_ffree", "number", "inodes", "reader"),
    "statfs_namemax": ("Volume: statfs f_namemax", "number", "bytes", "reader"),
    "statfs_flags": ("Volume: statfs f_flag of the read-only view mount", "named", "list of ST_* names, lowercase", "reader"),
    "mount_options": ("Volume: the superblock options /proc/self/mountinfo shows for the view mount", "named", "list of option words as the driver prints them", "reader"),
    "mount_options_raw": ("Volume: the bytes of the key mount_options, only when one of them is not valid UTF-8", "text", "list of the options in hex, in the same order", "reader"),
}


def now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


sha256_file = fl.sha256_file


def git_blob(path):
    data = Path(path).read_bytes()
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()[:7]


def volume_record(fs, given, size):
    """The view's volume record of what the VM gave: the common keys first."""
    first = {"format": fs, "label": given["label"], **{k: given[k] for k in ("label_raw",) if k in given}, "uuid": given["uuid"], "bytes": size}
    sector = {"sector_size": fl.SECTOR} if fl.SECTOR != 512 else {}
    return {**first, **sector, **{k: v for k, v in given.items() if k not in ("label", "label_raw", "uuid")}}


def ordered(line):
    out = {k: line[k] for k in KEY_ORDER if k in line}
    out.update({k: line[k] for k in sorted(line) if k not in out})
    return out


# ---- proofs, checker -------------------------------------------------------------------------------------------------------------

def run_proof(case, img, obj):
    """The case's proof on `img` (exit code, output lines); (None, []) for a case without one: a fixture built through the log has
    no proofs, its tally (tools/corpus/common/tally.py) says which cases it holds."""
    if not (el.PROOFS / f"{case}.sh").is_file():
        return None, []
    env = el.tool_env()
    env.update({"IMG": str(img), "OBJ": obj})
    r = subprocess.run(["bash", str(el.PROOFS / f"{case}.sh")], env=env, capture_output=True, text=True, errors="replace")
    return r.returncode, [x for x in formats.lines(r.stdout) if x.strip()]


def view_fields(case):
    if not (el.PROOFS / f"{case}.sh").is_file():
        return []
    m = re.search(r"^# view-fields:(.*)$", (el.PROOFS / f"{case}.sh").read_text(encoding="utf-8"), re.M)
    return m.group(1).split() if m else []


def observed_volume(vol):
    """The keys of the view's volume record `vol` that the format wants in the observation (OBSERVED_VOLUME), or None when it names
    none. A key the driver gave no value for because it refused the volume is null; any other missing key is el.Fatal."""
    names = el.FMT.OBSERVED_VOLUME
    if not names:
        return None
    lost = [k for k in names if k not in vol and k != "state" and vol.get("state") not in fl.UNOPENED]
    if lost:
        raise el.Fatal(f"OBSERVED_VOLUME names {', '.join(lost)}, which the view's volume record does not have (it has {', '.join(vol)})")
    return {k: vol.get(k) for k in names}


STATES = ("clean", "fixed", "report-only", "abort")   # a check's states, the worse the later


def case_states(checked, cases):
    """{case: its state or None} from the format's case_state; el.Fatal for a state that is none, or worse than the run's own."""
    ended = [f"{' '.join(r['argv'][:2])}: {r['ended']}" for r in checked["runs"] if r.get("ended")]
    if ended and checked["state"] != "abort":
        raise el.Fatal(f"the format's check gave {checked['state']}, and a run did not come to its end ({ended[0]}): that is `abort`")
    out = {c: el.FMT.case_state(c, checked) for c in cases}
    for what, s in [("check", checked["state"])] + [(f"case_state of {c}", s) for c, s in out.items() if s is not None]:
        if s not in STATES:
            raise el.Fatal(f"the format's {what} gave the state {s!r}: {', '.join(STATES[:-1])} or {STATES[-1]}")
        if STATES.index(s) > STATES.index(checked["state"]):
            raise el.Fatal(f"the format's {what} gave {s}, and its check only {checked['state']}: `state` counts every run")
    return out


def made_objects(argvs, folder):
    """The view's paths of what the build's commands made in the case's folder and left there, the folder too: every path under it that a
    command names whole, without what a later rm, rmdir, unlink or mv took away."""
    top, out = f"/cases/{folder}", []
    for argv in argvs:
        argv = [str(a) for a in argv]
        named = [re.sub(r"^(\$MOUNT|\$WORK/source)(?=/)", "", a).rstrip("/") for a in argv if a.startswith(("$MOUNT/", "$WORK/source/", "/cases/"))]
        named = [p for p in named if p == top or p.startswith(top + "/")]
        gone = named if {os.path.basename(a) for a in argv[:3]} & {"rm", "rmdir", "unlink", "unlink-many"} or any(re.match(r"(rm|rmdir|unlink|kill_file) ", a) for a in argv) else \
            [p for p in named if p != re.sub(r"^\$MOUNT|/$", "", argv[-1])] if os.path.basename(argv[0]) == "mv" else []
        out = [p for p in out if not any(p == g or p.startswith(g + "/") for g in gone)] + [p for p in named if p not in gone]
    return list(dict.fromkeys(out))


def built_in(made, folder):
    """made_objects of the build record; none for a case without a folder, and for a format whose view is no mounted tree."""
    return () if el.FMT.NO_MOUNT else made_objects([e["argv"] for e in fl.log_runs(made)], folder)


def checker_word(state, before, after, case, mtype=None, refused=False, lies=(), cases=(), made=(), reference=None, partial=None, volumes=None):
    """The case's checker word from the format's verdict (formats.Format.check) and the view lines of the case (the format's
    case_lines) before and after the repair. A case without a line in either is judged by the whole view, without what is under the
    folders of the fixture's other `cases`: a state of the volume (CASE_FOLDERS False), or a case that only the view of the volume as it `lies`
    shows, which the volume's own recovery removes from `before`. When the driver refused the volume before the repair, the word is
    `reference`'s, that of the comparison with the volume before its damage (undamaged.py). Without one: `unobserved`, unless one of the
    `made` objects (made_objects) is not at its place after it, which is a loss. When the driver refused a part of the case's lines, `partial`
    ({"base", "window", "steps", "held": the paths that the damaged image's dump lists, "cases": filled here}) has what it held (undamaged.partly). volumes: the volume records before and after the
    repair, of a volume the reader opened: a value lost there is a loss of each of its cases (undamaged.volume_lacks; partial's "volume": the undamaged one's record). What is lost is said in partial's `cases`.
    Nothing to compare in any other volume is el.Fatal."""
    if state == "clean":
        return "no-change"
    if state == "fixed":
        folder = el.FMT.case_folder(case, mtype or el.FMT.MOUNT_TYPE)
        pick = lambda ls: list(el.FMT.case_lines(ls, case, folder))  # noqa: E731
        before = undamaged.types_corrected(before, after)
        old, new = pick(before), pick(after)
        if not old and refused:
            return reference or "fix-discards-data" if reference or set(made) - {x["path"] for x in after} else "unobserved"
        if not old and not new and (not el.FMT.CASE_FOLDERS or pick(lies)):
            others = tuple(f"/cases/{el.FMT.case_folder(c, mtype or el.FMT.MOUNT_TYPE)}/" for c in cases if c != case)
            old, new = ([x for x in ls if not (x["path"] + "/").startswith(others)] for ls in (before, after))
        if not old:
            raise el.Fatal(f"the view has no line of {case} to compare after the checker's repair: the plug-in's case_lines names them")
        partial = partial if partial is not None else {}
        counted = undamaged.counts_corrected([*before, *(partial.get("base") or [])], after)
        of_volume, new_values = (f(*volumes, partial.get("volume")) if volumes else [] for f in (undamaged.volume_lacks, undamaged.volume_added))
        if undamaged.unreadable(old):
            lost, why, held = undamaged.partly(old, new, after, *(partial.get(k) for k in ("base", "window", "steps", "sound")), counted, partial.get("held") or ())
            lost = lost + of_volume
            why = None if lost else why
            partial.setdefault("cases", {})[case] = {k: v for k, v in (("lacks", some(lost)), ("added", some(held + new_values)), ("unknown", why)) if v}
            return undamaged.word(lost, why)
        lost = undamaged.partly(old, new, after, counted=counted)[0] + of_volume
        old, new = (sorted(json.dumps({**x, "nlink": "counted"} if x["path"] in counted else x, sort_keys=True) for x in ls) for ls in (old, new))   # the driver lists a folder in an order of its own
        same = old == new and not of_volume
        if not same or new_values:
            partial.setdefault("cases", {})[case] = {k: v for k, v in (("lacks", [] if same else some(lost or ["the view lines differ"])), ("added", some(new_values))) if v}
        return "fix-no-loss" if same else "fix-discards-data"
    return state   # report-only, abort


def lost_by_repair(state, refused_before, refused_after, repaired):
    """Whether all of a case is lost because the driver will not open what the repair left: the repair wrote, and either the reader had a
    view before it, or the verdict is that it fixed the volume (the view before is then the undamaged volume's, record-format section 7).
    A volume that was refused before and is left so with another verdict has that verdict's word."""
    return refused_after and repaired and (state == "fixed" or not refused_before)


SKIPS = 8     # accesses that the kernel does not come back from, of one view
LISTED = 50   # so many differences of a repair are named


def some(xs):
    return xs[:LISTED] + ([f"... {len(xs) - LISTED} more"] if len(xs) > LISTED else [])


def undamaged_volume(build, owner, wdir, view, mount, siblings, ran, design, seed):
    """What the volume held before its damage (undamaged.py): {"base": its view lines or None, "volume", "window", "steps": undamaged.lacks_steps's
    first arguments or None, "from": which of them it is, "passed_over": why the volume before the edits is no reference}. view(disk, options,
    whether they are those of a replay): the view job; ran: the log's commands, None without content ranges."""
    base, refused = None, None
    try:
        made = undamaged.base_disks(build, owner, wdir)
        if made:
            disk, kept = made
            facts = tl.file_facts(tl.plugin(el.FS), disk, [(p, role) for p, (_, role) in zip(el.sibling_disks(disk), siblings)])
            again = el.FMT.replayed_options(facts["volume"], mount)
            base = view(disk, mount if again is None else again, again is not None)
            if not kept and any("encrypted" in (x.get(f"{el.FS}:statx_attributes") or []) for x in base["view"]):
                base, refused = None, "encrypted names and contents differ in every build"
    except (el.Fatal, tl.Fatal) as e:
        base, refused = None, str(e)[:300]
    if base:
        return {"base": base["view"], "volume": base["volume"] if again is None else undamaged.opened_as(base["volume"], None), "window": None if kept else undamaged.build_window(build),
                "from": "the shared base's disks" if kept else "the volume before its edits, built again from the log"}
    sound = {"sound": not undamaged.edited(build, el.FMT.EDIT_TOOLS)}
    if ran is None:
        return {"passed_over": refused, **sound}
    return {**sound, "steps": (contents.expected(ran, design, seed)[0], *contents.objects(ran, seed)), "from": "what the build's steps wrote: objects, sizes, bytes and link targets, no metadata",
            "passed_over": refused}


def repair_reference(ref, after):
    """What the repaired copy `after` (the view job's result) of a volume that the reader refused lacks of `ref` (undamaged_volume): {"word", "from",
    "lacks", "added", "unknown": why there is no word, "passed_over"}."""
    out, why = {k: ref.get(k) for k in ("from", "passed_over")}, None
    if ref.get("base"):
        lost, added = undamaged.lacks(ref["base"], ref["volume"], after["view"], after["volume"], ref["window"])
        out["volume_differs"] = undamaged.volume_differs(ref["volume"], after["volume"])
    elif ref.get("steps"):
        lost, added, why = undamaged.lacks_steps(*ref["steps"], after["view"])
    else:
        return {"unknown": ref.get("passed_over") or "the image is no edit of a volume that the reader opens, and its log gives no content ranges"}
    return {"word": undamaged.word(lost, why), **out, "lacks": some(lost), "added": some(added), "unknown": why}


def no_replay(dmesg, boot):
    """el.Fatal when the kernel log of a boot that should replay no log says that the driver did (the format's REPLAY_LINES)."""
    start = next((i for i, x in enumerate(dmesg) if formats.KMSG_MARK in x), -1)
    line = next((x for x in dmesg[start + 1:] if el.FMT.REPLAY_LINES and re.search(el.FMT.REPLAY_LINES, x)), None)
    if line:
        raise el.Fatal(f"the driver replays a log in the boot of the {boot}: {line}. view_options opens the volume as it lies, "
                       "and replayed_options says when it has a log to replay")


QUIET = {"reads-as-valid", "unobserved"}   # reader words that go with no kernel line; every other one explains some


def catalog_records(ids):
    """{id: the catalog's record} of the cases and invariants among `ids`."""
    recs = {}
    for name in ("cases.jsonl", "invariants.jsonl"):
        p = el.CATALOG / name
        for line in p.read_text(encoding="utf-8").splitlines() if p.is_file() else []:
            r = json.loads(line) if line.strip() else {}
            if r.get("id") in ids:
                recs[r["id"]] = r
    return recs


def expected_words(ids):
    """{id: the reader words the catalog expects of the case or invariant: `expected.reader` and `expected.observed.reader`}."""
    exp = {c: r.get("expected") or {} for c, r in catalog_records(ids).items()}
    return {c: cmp.words(e.get("reader")) | cmp.words((e.get("observed") or {}).get("reader")) for c, e in exp.items()}


def bare_line(line):
    """A kernel line without what differs from boot to boot: the time stamp, the process, an address."""
    return re.sub(r"\b(comm:? |pid:? ?|cpu:? ?)\S+|\b(0x)?[0-9a-f]{16}\b", r"\1", re.sub(r"^\[ *\d+\.\d+\] *", "", line), flags=re.I)


def case_context(design):
    """The design's `"context"`: {case: {name in its folder: reason}}, what is there to compare with or to build the case: it is read, and
    what the driver says of it is not in the case's word."""
    out = design.get("context") or {}
    fine = lambda n, why: n and n.split("/")[0] != "subject" and not {"", ".", ".."} & set(n.split("/")) and isinstance(why, str) and why.strip()  # noqa: E731
    if not isinstance(out, dict) or not all(isinstance(x, dict) and x and all(fine(n, why) for n, why in x.items()) for x in out.values()):
        raise el.Fatal('the design\'s "context" is {"<case>": {"<name in its folder, not subject>": "<reason>"}}')
    return out


def not_read(read, lines, folder):
    """The view's paths in the case's folder that the reader run did not take up. `read`: the run's `read` (vmjob.READ), or None in it when
    the driver refused the volume or the case."""
    inside = lambda p: p == f"/cases/{folder}" or p.startswith(f"/cases/{folder}/")  # noqa: E731
    again = tuple(p for p in read if p and p.endswith("/"))
    return [] if None in read else [x["path"] for x in lines if inside(x["path"]) and x["path"] not in read and not x["path"].startswith(again)]


def unexpected(obs, design, refused=False, unbroken=None):
    """What an observation shows that nobody said it would, one text each: a disagreement of view and dump, a dump that contradicts
    itself, an object of a case's folder that the reader run did not read, a file whose bytes are not what the build wrote, a reader or checker word that is none of those the catalog states
    (compare.word_difference; `refuses` in the design states that word for all), a kernel line of any boot. A loud case is one the catalog expects a word of that is not QUIET. A kernel line is expected in a
    loud case's own boot (reader_alone; the reader run too when every case is loud); in any other boot of the whole volume when a loud
    case's own boot shows the same line (bare_line); or when the design says `"kernel_warnings_expected"`. The lines of a refused
    read-write open (`read_write`) are expected only when the catalog expects `read-only-only` or `refuses` of a case of the volume.
    `"refuses"` in the design expects them all when the driver refused the volume, or every case of it. Where it refused a part (an LVM
    pool among sound ones), a line is expected only when it is about a case that was refused, or that the catalog expects such a word
    of, by the format's line_case. A line that line_case names a case for is that case's in any fixture.
    `read-only-only` where the catalog expects `not-detected` is no doing of the break when the volume before it gives that word too
    (`unbroken`: {id: word}): accepted, and the entry in `disagreements` says so.
    When the driver `refused` the view, which may_refuse let pass, there was nothing to compare: no disagreement counts.
    The rest is accepted by the design only: `"accepted": [{"text", "reason"}]`, `text` a part of what is named here. What it accepts goes
    into the `disagreements` of `obs` too: `accepted`, the reason, on an entry that is there, else {"what", "accepted"}."""
    accepted = tl.accepted(design)
    obs["disagreements"] = [{k: v for k, v in d.items() if k != "accepted"} for d in obs["disagreements"] if "what" not in d]
    differs = {f"disagreement: {json.dumps(d, ensure_ascii=False)}": d for d in obs["disagreements"] if not refused}
    out = list(differs)
    out += [] if refused else obs.get("content") or []
    out += obs.get("stale") or []
    out += [f"the list of {p} is longer than our limit ({said}), which says nothing about the driver" for p, said in obs.get("over_limit", {}).items()]
    out += [f"dump contradicts itself: {json.dumps(d, ensure_ascii=False)}" for d in obs["dump_self_inconsistent"]]
    out += [f"not read: {len(ps)} object(s) of {c}, the first {ps[0]}" for c, ps in obs.get("unread", {}).items()]
    words = expected_words(set(obs["cases"]))
    loud = {c for c, w in words.items() if w - QUIET}
    never_back = {c: x["reader"] for c, x in obs["cases"].items() if x.get("reader") in cmp.NO_RETURN}
    for c, got in never_back.items():
        if words.get(c) == {"unobserved"}:
            out.append(f"reader word of {c}: {got}, which the catalog has to expect")
        elif got in words.get(c, ()) and "-INV-" not in c:
            out.append(f"reader word of {c}: {got}, of a valid form")
    if not any(got in words.get(c, ()) for c, got in never_back.items()):
        out += [f"{boot}: {x['word']} at {x['at']} of {x.get('object') or 'the volume'}" for boot, xs in obs.get("stuck", {}).items() for x in xs]
    refuses = design.get("refuses") is True
    recs = catalog_records(set(obs["cases"]))
    for c, x in obs["cases"].items():
        for role in ("reader", "checker"):
            got = x.get(role)
            want = got not in (None, "unobserved") and not (refuses and got == "refuses") and cmp.word_difference(recs.get(c, {}), role, got)
            if want:
                also = x.get("also") if role == "reader" else None
                said = (f"{role} word of {c}: {got}" + (f" (also {', '.join(also)})" if also else "") + f", and the catalog expects {' or '.join(want)}"
                        + (", which holds beside it" if set(also or ()) & set(want) else ""))
                if role == "reader" and got == "read-only-only" and "not-detected" in want and not also and (unbroken or {}).get(c) == got:
                    obs["disagreements"].append({"what": said, "accepted": "the volume before the break gives the same word"})
                else:
                    out.append(said)
    out_of_use = {c for c, x in obs["cases"].items() if x.get("reader") == "refuses"}
    whole = refused or out_of_use == set(obs["cases"])
    if not (design.get("kernel_warnings_expected") or refuses and whole):
        loud |= out_of_use if refuses else set()
        log = obs["kernel_log"]
        own = [x for c, ls in log.get("reader_alone", {}).items() if c in loud for x in ls] + (log.get("reader", []) if loud >= set(obs["cases"]) else [])
        opens = any(w & {"read-only-only", "refuses"} for w in words.values())
        own = set() if refuses else set(map(bare_line, own))

        def expected(line, alone=None):
            about = el.FMT.line_case(line, sorted(obs["cases"])) or alone
            return about in loud if about else bare_line(line) in own
        for boot, lines in log.items():
            if boot == "context" or boot == "read_write" and opens:   # a design's reason stands for the first
                continue
            for c, ls in lines.items() if boot == "reader_alone" else [(None, lines)]:
                out += [f"kernel ({'reader, ' + c if c else boot}): {x}" for x in ls if not expected(x, c)]
    left = []
    for x in dict.fromkeys(out):
        why = next((a["reason"] for a in accepted if a["text"] in x), None)
        if why is None:
            left.append(x)
        elif x in differs:
            differs[x]["accepted"] = why
        else:
            obs["disagreements"].append({"what": x, "accepted": why})
    return left


def refusal_expected(ids, design, once=False):
    """True when the design (`"refuses": true`) or one of the cases or invariants `ids` says that the driver refuses the volume:
    `refuses` as a case's `expected.reader` or an action of an invariant's list; also `read-only-only` when the volume was opened
    `once`, the way the format's commands do, and no read-only open was tried (NO_MOUNT)."""
    if design.get("refuses") is True:
        return True
    says = {"refuses", "read-only-only"} if once else {"refuses"}
    for name in ("cases.jsonl", "invariants.jsonl"):
        p = el.CATALOG / name
        for line in p.read_text(encoding="utf-8").splitlines() if p.is_file() else []:
            r = json.loads(line) if line.strip() else {}
            if r.get("id") in ids:
                reader = (r.get("expected") or {}).get("reader")
                words = [reader] if isinstance(reader, str) else [e.get("action") for e in reader or [] if isinstance(e, dict)]
                if says & set(words):
                    return True
    return False


def registry_rows(keys):
    rows = []
    for k in sorted(keys):
        meaning, kind, enc, src = el.FMT.REGISTRY.get(k) or REGISTRY.get(k.split(":", 1)[1]) or ("(not described)", "text", "", "reader")
        if "|" in meaning + enc:
            raise el.Fatal(f"registry row {k}: a '|' would split the table")
        rows.append(f"| `{k}` | {meaning} | `{kind}` | {enc} | `{src}` |")
    return "\n".join(rows) + "\n"


# ---- main ------------------------------------------------------------------------------------------------------------------------

def fixture_image(folder, slug):
    """The fixture's `image` file in the store: its own <slug>-img0.vhdx, or the shared image its manifest names (a fixture that
    reads another fixture's image, written by new-fixture.py --shares)."""
    man = folder / f"{slug}.manifest.json"
    if man.is_file():
        for e in json.loads(man.read_text(encoding="utf-8")).get("images") or []:
            if isinstance(e, dict) and e.get("role") == "image" and fl.image_owner(e.get("file")) not in (None, slug):
                return fl.image_dir(el.FS) / e["file"]
    return fl.image_dir(el.FS) / f"{slug}-img0.{fl.CONTAINER}"


def observe(slug, packing, work, validate=True):
    fs, fmt = el.FS, el.FMT
    folder = el.REPO / "images" / fs
    img = fixture_image(folder, slug)
    if not fl.is_kept(img):
        raise el.Fatal(f"image not found: {img}")
    owner = fl.image_owner(img.name)   # the fixture that made the image: its slug is the keys' seed, and the content seed when no shared base says another
    shared = owner != slug
    keys_file = folder / f"{slug}.keys.json"
    keys_args = ["--keys", str(keys_file)] if keys_file.is_file() else []
    build = json.loads((folder / f"{slug}.build.json").read_text(encoding="utf-8"))
    made = json.loads((folder / f"{owner}.build.json").read_text(encoding="utf-8")) if shared else build
    seed = fl.content_seed(made, owner)
    fl.use_drives(made)
    cases = fl.aimed_cases(build) or fl.aimed_cases(made)   # a shared image's fixture reads the cases its owner aimed at
    mount, mtype = fl.log_mount(made)
    how = ["--opts", ",".join(mount)] + (["--type", mtype] if mtype not in (None, fmt.MOUNT_TYPE) else [])
    variants, design, design_file = {}, False, {}
    if packing and Path(packing).is_file():
        data = json.loads(Path(packing).read_text(encoding="utf-8"))
        design = data.get("slug") == owner   # a design file (build brief): no proofs, the tally says what the image holds
        design_file = data if design else {}
        for fx in data.get("fixtures", []):
            if fx.get("slug") == owner:
                variants = fx.get("variants") or {}
    if (el.CATALOG / "designs" / f"{owner}.json").is_file():
        design = True   # an image built through the log from a design: no proofs
        design_file = design_file or json.loads((el.CATALOG / "designs" / f"{owner}.json").read_text(encoding="utf-8"))
    el.TOOL_LIMIT = design_file.get("tool_limit", formats.TOOL_LIMIT)   # seconds, for a checker or dump that is known to take longer
    if type(el.TOOL_LIMIT) is not int or el.TOOL_LIMIT < 1:
        raise el.Fatal(f'the design\'s "tool_limit" is a number of seconds, not {el.TOOL_LIMIT!r}')
    limit = design_file.get("folder_limit")   # of the entries of one folder, for a listing that is known to have no end
    if limit is not None and (type(limit) is not int or limit < 1):
        raise el.Fatal(f'the design\'s "folder_limit" is a number of entries, not {limit!r}')
    how += ["--folder-limit", str(limit)] if limit else []
    breaks, refusal = design_file.get("break_steps"), design_file.get("refusal")
    if refusal is not None and not (isinstance(refusal, str) and refusal.strip() and breaks):
        raise el.Fatal('the design\'s "refusal" is the text that the driver refuses the volume with, and needs "break_steps": how many of the last steps are the break')
    owner_tally = folder / f"{owner}.tally.json"
    if shared and owner_tally.is_file():   # the variant values the owner's image holds are this image's too
        for c, e in json.loads(owner_tally.read_text(encoding="utf-8")).get("cases", {}).items():
            if isinstance(e, dict) and e.get("variant") and not variants.get(c):
                variants[c] = e["variant"]
    wdir = Path(work) / slug
    if wdir.exists():
        shutil.rmtree(wdir)
    copies = {}
    # a stays as stored (the dump, the tally and the proofs read it); v is the view's: a read-only mount still writes (orphan
    # cleanup, an ext4_error's record), so the view never runs on the copy the dump tools read
    for k in ("a", "b", "c", "v"):
        (wdir / k).mkdir(parents=True)
        copies[k] = wdir / k / fl.work_name(img.name)   # the raw disk, <owner>-img0.dd
    before = sha256_file(img)   # the store file, a VHDX: the manifest's hash
    # a multi-file fixture's other files (<owner>-img1.vhdx: ext4's external journal device), each with its role; every
    # copy folder gets them too, so each VM boot has them as /dev/vdb, ... (envlib.vm_job)
    gone = fmt.missing = fl.missing_devices(made)
    siblings = [(p, tl.sibling_role(fs, made, i)) for i, p in enumerate(el.sibling_disks(img), 1) if i not in gone]
    if any(r is None for _, r in siblings):
        raise el.Fatal(f"{siblings[-1][0].name} has no role: configuration.devices, or tally_{fs}.SIBLING_ROLES")
    sib_hash = {p.name: sha256_file(p) for p, _ in siblings}
    for k in copies:   # a: each disk unpacked sparsely from its VHDX (fixturelib.unpack_image); b, c and v sparse copies of a
        for f in [img] + [p for p, _ in siblings]:
            dest = copies[k].parent / fl.work_name(f.name)
            if k == "a":
                fl.unpack_image(f, dest)
            else:
                subprocess.run(["cp", "--sparse=always", str(copies["a"].parent / dest.name), str(dest)], check=True)
    raw = {f.name: copies["a"].parent / fl.work_name(f.name) for f in [img] + [p for p, _ in siblings]}

    how_view, content_problems = [], []   # the view's contents argument
    if fl.log_notes(made, contents.MARK):   # what each file must hold
        ran = [e["argv"] for _, x in rp.recipe(made)[1] for e in (x if isinstance(x, list) else [x])]
        want, content_problems = contents.expected(ran, design_file, seed)
        (wdir / "contents.json").write_text(json.dumps({"files": want}, ensure_ascii=False), encoding="utf-8")
        how_view = ["--contents", wdir / "contents.json"]
    folder_of = lambda c: fmt.case_folder(c, mtype or fmt.MOUNT_TYPE)  # noqa: E731
    logged = [str(a) for e in fl.log_runs(made) for a in e["argv"]]
    others_of = lambda k: [(copies[k].parent / fl.work_name(p.name), role) for p, role in siblings]  # noqa: E731
    if refusal and (siblings or gone):
        raise el.Fatal('"refusal" is for a volume of one disk: the volume before the break is the second')
    before_break = undamaged.unbroken_disk(made, owner, undamaged.empty(wdir / "unbroken"), breaks) if refusal else None
    how += ["--refusal", refusal] if refusal else []
    el.UNBROKEN = (refusal, before_break) if refusal else None

    def beside_unbroken(k):
        """The volume before the break as the second disk of copy `k`, for a design with a "refusal"."""
        if before_break:
            subprocess.run(["cp", "--sparse=always", str(before_break), str(copies[k].with_name(copies[k].name.replace("-img0.", "-img1.")))], check=True)
    for k in ("b", "c", "v"):
        beside_unbroken(k)
    kernel_log, opened, was_read, context = {}, {}, {}, case_context(design_file)   # was_read: {case: the paths its boots read}

    def fresh_copy(k):
        """copies[k], made from the image as stored (a)."""
        shutil.rmtree(wdir / k, ignore_errors=True)
        shutil.copytree(copies["a"].parent, wdir / k, ignore=lambda d, names: [n for n in names if not n.endswith(".dd")],
                        copy_function=lambda s, d: subprocess.run(["cp", "--sparse=always", s, d], check=True))
        copies[k] = wdir / k / copies["a"].name
        beside_unbroken(k)

    def may_refuse(ids, why, once=False):
        if not refusal_expected(ids, design_file, once):
            raise el.Fatal(f"the driver refuses the volume ({why}), which neither the design (\"refuses\": true) nor the `expected` of "
                           f"{', '.join(ids)} says: a wrong kernel, option or device looks the same")

    def read_boot(k, ids, label):
        """The reader run of the cases `ids` in one boot on copy `k`: their words (without what the kernel log adds), the words that
        hold beside them, its problem lines without those of a refused read-write open, which go to the kernel log's `read_write`."""
        about = {c: list(context[c]) for c in ids if c in context}
        try:
            read = el.vm_job(copies[k], ["read", *how] + [x for c in ids for x in ("--case", c)] + (["--context", json.dumps(about)] if about else [])
                             + (["--case-limit", os.environ["CORPUS_CASE_LIMIT"]] if os.environ.get("CORPUS_CASE_LIMIT") else []) + keys_args,
                             work=wdir, label=label, known=places)
        except el.Stuck as e:
            places.add(e.place)
            stuck_at.update({c: noted(e) for c in ids})
            was_read.update({c: {None} for c in ids})
            return {c: e.word for c in ids}, {}, []
        stuck_at.update({c: {"word": "hangs", "kind": "without-end", **x} for c, x in read["endless"].items()})
        over.update(read["over"])
        if again is None:
            no_replay(read["dmesg"], "reader run")
        # a folder the build made (a step names it, or the case's trigger ran) and the reader does not find is the volume's doing:
        # error-on-access
        never = [c for c in read["missing"]
                 if not any(re.search(rf"/cases/{re.escape(folder_of(c))}(/|$)|/triggers/{c}\.sh$", a) for a in logged)]
        if never and fmt.CASE_FOLDERS:
            raise el.Fatal(f"the build makes no /cases/<ID> for {', '.join(never)}: a design's mistake, not a reader's word")
        if read["volume_word"] == "refuses":
            may_refuse(ids, "the reader run", fmt.NO_MOUNT)
        words = {c: (read["volume_word"] if c in never else w) for c, w in read["words"].items()}
        for c in [c for c, w in words.items() if w == "refuses" and read["volume_word"] != "refuses"]:   # a read_case hook's word
            may_refuse([c], f"the read of {c}", fmt.NO_MOUNT)
        for c in ids:
            was_read.setdefault(c, set()).update(read["read"] if words[c] != "refuses" else [None])
        refused_lines, own_lines = el.read_write_lines(read["dmesg"])
        own_lines, context_lines = el.context_lines(own_lines)
        if el.kernel_problems(context_lines):
            known = kernel_log.setdefault("context", [])
            known += [x for x in el.kernel_problems(context_lines) if bare_line(x) not in set(map(bare_line, known))]
        if refused_lines:
            kernel_log["read_write"] = el.kernel_problems(refused_lines)
        if read["read_write"]:
            opened["read_write_open"] = read["read_write"]
        return words, {c: w for c, w in read["also"].items() if c not in never}, el.kernel_problems(own_lines)

    def in_vm(hook, k, **data):
        """The format's `hook` in the build VM on copy `k` (made from a when it is not there); its kernel log lines are kept."""
        if k not in copies:
            fresh_copy(k)
        f = wdir / f"{hook}.json"
        f.write_text(json.dumps({"hook": hook, "roles": [role for _, role in siblings], **data}), encoding="utf-8")
        res = el.vm_job(copies[k], ["hook", *how, "--tool-limit", el.TOOL_LIMIT, "--file", f], work=wdir, label=f"vm-{hook}")
        kernel_log[hook] = el.kernel_problems(res["dmesg"])
        return res["result"]

    over = {}     # {folder: OVER_<N>_ENTRIES}: a list longer than our limit
    places, stuck, stuck_at = set(), {}, {}   # where the kernel did not come back: for run_watched; {boot of the view: records}; {case: its word's record}

    def noted(e):
        log = el.kernel_problems(e.lines)
        return {**e.record(), **({"log": some(list(dict.fromkeys(log)))} if log else {})}

    def view_job(k, argv, label, boot):
        """A view job on copy `k`. An access that the kernel does not come back from is left out of the next try; at the open, or where the plug-in does not
        name the object, the view is empty and the volume's state the word."""
        skip = []
        while True:
            try:
                return el.vm_job(copies[k], ["view", *argv, "--seed", seed, *(["--skip", json.dumps(skip)] if skip else [])] + keys_args,
                                 work=wdir, label=label, known=places)
            except el.Stuck as e:
                stuck.setdefault(boot, []).append(noted(e))
                places.add(e.place)
                if not (e.at == "access" and (e.object or "").startswith("/")) or len(skip) == SKIPS or {"object": e.object, "op": e.op, "word": e.word} in skip:
                    return {"view": [], "volume": {"label": None, "uuid": None, "state": e.word}, "dmesg": [], "uname": e.uname or el.kernel()}
                skip.append({"object": e.object, "op": e.op, "word": e.word})
    try:
        view = view_job("v", [*how, *how_view], "vm-view", "view")
    except el.Fatal as e:
        # a volume the driver refuses to mount (ext4-64k-encrypt: a block size above the page size with encrypt): the view is
        # the volume line alone, state `refused`; the kernel log says why (observation kernel_log.view); the reader word follows
        # from the read job's own mount (refuses), the checker word from the checked copy
        if not getattr(e, "refused", False):
            raise
        may_refuse(cases, str(e))
        view = dict(e.result, view=[], volume={"label": None, "uuid": None, "state": "refused"})
    no_replay(view["dmesg"], "view of the volume as it lies")
    lines, vdrv = view["view"], view["volume"]
    uname = view["uname"]
    numbers = [x["object"] for x in lines if x.get("object") is not None]   # an entry the driver could not stat has no object number
    dump_text = f"# fixture: {slug}\n" + (in_vm("dump", "d", numbers=numbers) if "dump" in fmt.IN_VM else
                                          fmt.dump(el, copies["a"], others_of("a"), numbers, wdir / "a" / "dump.cmds"))
    vol = volume_record(fs, vdrv, copies["a"].stat().st_size)
    kept_volume = observed_volume(vol)
    lines.sort(key=lambda d: d["path"].encode("utf-8"))

    paths = {x["path"] for x in lines}
    obs_cases, proofs = {}, {}
    view_name, dump_name = f"{slug}.view.jsonl", f"{slug}.dump.txt"
    for c in cases:
        subj, ctrl = f"/cases/{folder_of(c)}/subject", f"/cases/{folder_of(c)}/control"
        if design:
            continue
        rc, out = run_proof(c, copies["a"], subj)
        obs_cases[c] = {"present": rc == 0 if rc is not None else None,
                        "proof": {"subject": rc, "control": run_proof(c, copies["a"], ctrl)[0] if ctrl in paths else None},
                        "proof_output": out}
        proof = {"contains": [x for x in out if x in dump_text][:3], "fields": view_fields(c)}
        proofs[c] = {k: v for k, v in proof.items() if v}

    def write_view(path, volume, lines):
        """Line by line: the view of a directory of millions of entries is gigabytes."""
        rows = formats.view_rows(fmt, el, copies["a"], {"fixture": slug, "volume": volume}, [ordered(x) for x in lines])
        fl.write_lines(path, (json.dumps(x, ensure_ascii=False) + "\n" for x in rows))
    # the view of the volume as it lies first: the tally names a case by the path it shows (an encrypted name by its view name)
    write_view(wdir / view_name, vol, lines)
    tallied, tally_path, facts = tl.tally_fixture(fs, slug, images=[(img, "image")] + siblings, proofs=proofs,
                                                  variants={c: variants.get(c) or {} for c in cases}, raw=raw,
                                                  view=wdir / view_name)
    image_facts = facts[img.name]
    view_path = {x.get("object"): x["path"] for x in lines}
    disagreements = fmt.oracle(lines, image_facts, {**vol, "state": "refused"} if vol.get("state") in fl.UNOPENED else vol)   # the word a plug-in knows
    by_path = {f["path"]: tl.number_of(f) for f in image_facts["objects"] if tl.number_of(f) is not None}
    selfinc = [dict(x, path=view_path.get(by_path.get(x["path"]), x["path"])) for x in image_facts.get("self_inconsistent") or []]
    held = tl.held(tallied["cases"])
    if design:
        for c in cases:
            obs_cases[c] = {"present": c in held, "tally": tallied["cases"].get(c, {}).get("at"),
                            "proof": {"subject": None, "control": None}, "proof_output": []}

    again = fmt.replayed_options(image_facts["volume"], mount)   # the volume after the driver's own recovery
    replayed, shown_volume, shown_lines = None, vol, lines   # shown_*: what the fixture's view has
    if again is not None:
        if list(again) == list(fmt.view_options(mount)):
            raise el.Fatal(f"replayed_options gives the options of view_options ({','.join(again)}), which replay nothing")
        fresh_copy("p")
        since = time.time()
        try:
            second = view_job("p", ["--as-given", "--opts", ",".join(again), *how[2:], *how_view], "vm-replayed", "replayed")
        except el.Fatal as e:
            if not getattr(e, "refused", False):
                raise
            may_refuse(cases, f"the replay: {e}")
            second = dict(e.result, view=[], volume={"label": None, "uuid": None, "state": "refused"})
        kernel_log["replayed"] = el.kernel_problems(second["dmesg"])
        rvol = volume_record(fs, second["volume"], vol["bytes"])
        rlines = sorted(second["view"], key=lambda d: d["path"].encode("utf-8"))
        shown_volume, shown_lines = fmt.without_run_values(rvol, rlines, since, time.time(), fmt.built_at(made))
        replayed = None if rvol.get("state") in fl.UNOPENED else rlines
        shutil.rmtree(wdir / "p")
    write_view(folder / view_name, shown_volume, shown_lines)   # the fixture's view
    content_problems += (view if again is None else second).get("content") or []
    warned = lambda words, lines: {c: ("warn-continue" if lines and w == "reads-as-valid" else w) for c, w in words.items()}  # noqa: E731
    beside = lambda also, words, lines: {c: also.get(c, []) + ["warn-continue"] * bool(lines and w == "read-only-only" and "warn-continue" not in also.get(c, []))  # noqa: E731
                                         for c, w in words.items()}
    words, also, reader_problems = read_boot("b", cases, "vm-read")
    # a word of the open alone is every case's: no boot of its own can give another
    alone = len(cases) > 1 and set(words.values()) != {"refuses"} and \
        (fmt.NO_MOUNT or any(stuck_at.get(c, {}).get("at") != "open" for c in cases)) and \
        (reader_problems or set(words.values()) not in ({"reads-as-valid"}, {"read-only-only"}))
    words, also = warned(words, reader_problems), beside(also, words, reader_problems)
    if alone:   # one kernel line, read-only flip or shutdown of a shared boot is not every case's
        for c in cases:
            fresh_copy("r")
            stuck_at.pop(c, None)
            word, with_it, lines_of = read_boot("r", [c], f"vm-read-{c}")
            words.update(warned(word, lines_of))
            also.update(beside(with_it, word, lines_of))
            if lines_of:
                kernel_log.setdefault("reader_alone", {})[c] = lines_of
        shutil.rmtree(wdir / "r")
    unread = {c: left for c in cases if (left := not_read(was_read[c], lines if replayed is None else replayed, folder_of(c)))}
    absent = [f"{c}: {n}" for c, names in context.items() for n in names if c in cases and vol.get("state") not in fl.UNOPENED
              and f"/cases/{folder_of(c)}/{n}" not in {x["path"] for x in (lines if replayed is None else replayed)}]
    if absent:
        raise el.Fatal(f"the design's \"context\" names what the volume does not have: {', '.join(absent)}")
    unchecked = copies["c"].with_name(copies["c"].name + ".unchecked")   # what the checker started from, to see what it changed
    subprocess.run(["cp", "--sparse=always", str(copies["c"]), str(unchecked)], check=True)
    checked = in_vm("check", "c", volume=image_facts["volume"]) if "check" in fmt.IN_VM else \
        fmt.check(el, copies["c"], others_of("c"), image_facts["volume"])   # None: the format has no checker
    if checked and checked["repaired"] and not fl.same_content(copies["c"], unchecked):
        # a volume case has no control object; the checked copy is its control: the proof must fail where the checker undid it.
        # Only a repair makes it one: a forced check of a clean volume (e2fsck) rewrites s_mnt_count and s_lastcheck, which changes
        # the hash but undoes no case.
        for c in cases:
            if c in obs_cases and f"/cases/{folder_of(c)}/subject" not in paths and obs_cases[c]["proof"]["control"] is None \
                    and obs_cases[c]["proof"]["subject"] is not None:
                obs_cases[c]["proof"]["control"] = run_proof(c, copies["c"], f"/cases/{folder_of(c)}/subject")[0]
                obs_cases[c]["proof"]["control_from"] = "checked"
    after, after_error, after_log = [], None, []
    try:
        if checked and stuck and fl.same_content(copies["c"], unchecked):   # the checker changed nothing: the view before is the view after
            stuck["checked"] = stuck.get("view", [])
            res = {"view": lines if replayed is None else replayed, "volume": vdrv if replayed is None else second["volume"], "dmesg": []}
        elif checked:
            res = view_job("c", [*how, *how_view], "vm-checked", "checked")
        if checked:
            after, after_log = res["view"], res["dmesg"]
            if res["volume"].get("state") in fl.UNOPENED:
                after_error = f"{res['volume']['state']} at the {stuck['checked'][-1]['at']}"
    except el.Fatal as e:   # the checker left a copy the driver will not mount (e2fsck 1.47.4 replaying fast commits under
        if not getattr(e, "refused", False):
            raise
        after, after_error = [], str(e)[-300:]   # metadata_csum): nothing of the cases is left, the checker word says so
        after_log = e.result["dmesg"]
    if el.kernel_problems(after_log):
        kernel_log["checked"] = el.kernel_problems(after_log)
    states = case_states(checked, cases) if checked else {}
    unrepaired, reference, partial = lines if replayed is None else replayed, {}, {}
    volumes = (vdrv if replayed is None else undamaged.opened_as(second["volume"], vdrv), res["volume"]) if checked and after_error is None else None
    whole = replayed is None and vol.get("state") in fl.UNOPENED
    in_part = undamaged.unreadable(unrepaired)
    if checked and "fixed" in states.values() and after_error is None and (whole or in_part or undamaged.volume_added(*volumes)):
        partial = undamaged_volume(made, owner, undamaged.empty(wdir / "base"), lambda disk, opts, given: el.vm_job(
            disk, ["view", *(["--as-given", "--opts", ",".join(opts)] if given else how[:2]), *how[2:], *how_view, "--seed", seed] + keys_args,
            work=wdir, label="vm-undamaged"), mount, siblings, ran if how_view else None, design_file, seed)
        if not whole and not in_part:   # the view before the repair says all but what a value was that it had none of
            partial = {"volume": partial.get("volume")}
        partial["held"] = frozenset(fmt.dump_paths(dump_text))
        reference = repair_reference(partial, res) if whole else {}
    for c in cases:
        obs_cases.setdefault(c, {"present": None, "proof": {"subject": None, "control": None}, "proof_output": []})
        obs_cases[c]["reader"] = words.get(c, "refuses")
        if also.get(c):
            obs_cases[c]["also"] = also[c]
        if obs_cases[c]["reader"] in cmp.NO_RETURN:
            obs_cases[c]["stuck"] = {k: v for k, v in stuck_at[c].items() if k != "word"}
        if checked and states[c] is None:
            obs_cases[c]["unchecked"] = True   # said, so that a word lost some other way shows (schema, compare.py)
        elif checked:
            obs_cases[c]["checker"] = checker_word(states[c], unrepaired, after, c, mtype, whole, () if replayed is None else lines, cases,
                                                   built_in(made, folder_of(c)), reference.get("word"), partial, volumes) \
                if not lost_by_repair(states[c], whole, after_error is not None, checked["repaired"]) else "fix-discards-data"
    if partial.get("cases"):
        reference = {"from": "the view before the repair", **{k: partial[k] for k in ("from", "passed_over", "cases") if partial.get(k)}}
    others = in_vm("other_readers", "o") if "other_readers" in fmt.IN_VM else \
        [el.run_tool(argv, cwd=copies["a"].parent) for argv in fmt.other_readers(el, copies["a"], others_of("a"))]
    after_hash = sha256_file(img)

    e = el.env()
    tools = {"observe": f"tools/corpus/phase2/observe.py {git_blob(__file__)}",
             "vmjob": f"tools/corpus/phase2/vmjob.py {git_blob(el.VMJOB)}", **{p: e[p][0] for p in fmt.PACKAGES}}
    if checked:   # one run is the object, several (a check, a repair, a check) a list
        runs = checked["runs"]
        runs[-1]["output"] += [f"(observe: the checked copy does not mount: {after_error})"] if after_error else []
    shown = {x["path"]: x for x in [*(replayed or []), *lines]}
    facts_at = {**{o["path"]: o for o in image_facts["objects"]}, **{n: o for o in image_facts["objects"] if (n := tl.number_of(o)) is not None}}
    stale = exposes.stale_problems(design_file, shown, lambda x: fmt.unread_blocks(x, facts_at.get(x.get("object")) or facts_at.get(x["path"]) or {}),
                                   [copies["a"], *(p for p, _ in others_of("a"))])
    observation = {"$schema": fl.schema_ref("observation", el.REPO / ".corpus-work" / fs / "observe"), "fixture": slug,
                   "where": {"host": platform.node(), "route": f"wsl2 {el.vm_route()} (.claude/skills/corpus-base-setup/scripts/vm/vm-run.sh)",
                             "driver": f"linux {uname} (vm)", "tools": tools}, "timestamp": now(),
                   "images": {img.name: {"sha256_before": before, "sha256_after": after_hash},
                              **{p.name: {"sha256_before": sib_hash[p.name], "sha256_after": sha256_file(p)} for p, _ in siblings}},
                   "cases": obs_cases, "disagreements": disagreements, "dump_self_inconsistent": selfinc,
                   **({"volume": kept_volume} if kept_volume is not None else {}),
                   **opened,
                   **({"unread": unread} if unread else {}),
                   **({"stuck": stuck} if stuck else {}),
                   **({"content": content_problems} if content_problems else {}),
                   **({"stale": stale} if stale else {}),
                   **({"repair_reference": {k: v for k, v in reference.items() if k != "word" and v}} if reference else {}),
                   "kernel_log": {"view": el.kernel_problems(view["dmesg"]), "reader": reader_problems, **kernel_log},
                   **({"checker_run": runs[0] if len(runs) == 1 else runs} if checked else {}),
                   **({"checker_state": checked["state"]} if checked else {}),
                   **({"other_readers": others} if others else {})}
    over.update({x["path"]: said for x in [*lines, *(replayed or [])] if (said := (x.get("errors") or {}).get("readdir", "")).startswith("OVER_")})
    if over:
        observation["over_limit"] = over
    unbroken = {}
    if breaks and any(obs_cases[c]["reader"] == "read-only-only" and "not-detected" in (cmp.word_difference(r, "reader", "read-only-only") or ())
                      for c, r in catalog_records(set(cases)).items()):
        disk = before_break or undamaged.unbroken_disk(made, owner, undamaged.empty(wdir / "unbroken"), breaks)
        unbroken = el.vm_job(disk, ["read", *how] + [x for c in cases for x in ("--case", c)] + keys_args, work=wdir, label="vm-unbroken")["words"]
    odd = unexpected(observation, design_file, vol.get("state") in fl.UNOPENED, unbroken)
    if odd:
        observation["unexpected"] = odd   # build-design.sh ends NOT CLEAN on them
    view_entry = {"file": view_name, "driver": "linux", "mount": list(fmt.view_options(mount) if again is None else again)}
    if keys_args:
        view_entry["keys"] = keys_file.name   # the view was read with the keys file's keys added
    fl.write_lines(folder / dump_name, [dump_text])   # a new file renamed over the old (a dump may be hundreds of MB)
    manifest = {"$schema": fl.schema_ref("manifest"), "fixture": slug, "catalog": fs,
                **({"sector_size": fl.SECTOR} if fl.SECTOR != 512 else {}),
                "images": [{"file": img.name, "role": "image", "container": fl.CONTAINER, "bytes": fl.kept_bytes(img),
                            "sha256": after_hash}]
                + [{"file": p.name, "role": role, "container": fl.CONTAINER, "bytes": fl.kept_bytes(p), "sha256": sha256_file(p)}
                   for p, role in siblings],
                **({"missing_devices": [{"device": n, "role": fl.device_roles(made)[n]} for n in gone]} if gone else {}),
                "views": [fl.file_entry(folder / view_name, **{k: v for k, v in view_entry.items() if k != "file"})],
                "dumps": [fl.file_entry(folder / dump_name, tool=fmt.PACKAGES[0])],
                "tally": [fl.file_entry(tally_path)],
                "dependencies": [
                    *({"name": p, "version": e[p][0], "pin": el.tag(p, e[p][0]), "role": "dump-tool"} for p in fmt.PACKAGES),
                    {"name": "linux", "version": uname, "pin": el.linux_pin(e["linux"]),
                     "role": "driver"}],
                **fmt.disc_fields(el, copies["a"], view_entry["mount"])}
    fl.keep_published(manifest, folder / f"{slug}.manifest.json")   # what was published stays while the files are the same
    fl.atomic_write_text(folder / f"{slug}.manifest.json", json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    for line in expect.fill(folder / f"{slug}.manifest.json", el.REPO / "catalog" / fs):
        print(f"observe {slug}: expect: not derived: {line}", file=sys.stderr)
    odir = el.REPO / ".corpus-work" / fs / "observe"
    odir.mkdir(parents=True, exist_ok=True)
    scoped = {k for x in [shown_volume, *shown_lines] for k in x if ":" in k}
    fl.atomic_write_text(odir / f"{slug}.registry.md", registry_rows(scoped))
    fl.atomic_write_text(odir / f"{slug}.observation.json", json.dumps(observation, indent=2, ensure_ascii=False) + "\n")   # the last file
    if validate:
        fl.validate_written([folder / view_name, folder / f"{slug}.manifest.json", tally_path, odir / f"{slug}.observation.json"]
                            + ([keys_file] if keys_args else []), "observe")
    present = sum(1 for v in obs_cases.values() if v["present"] or v["present"] is None)
    return (f"observe {slug}: {present}/{len(cases)} present, {len(held)} cases tallied, "
            f"{sum('accepted' not in d for d in observation['disagreements'])} disagreement(s), {len(selfinc)} dump "
            f"self-inconsistenc(ies), {len(scoped)} scoped keys, "
            + (f"checker {checked['state']} (exit {', '.join(str(x['exit']) for x in runs)})" if checked else "no checker")
            + ("".join(f", the driver refuses the {x} (expected)" for x in
                       (["view"] if vol.get("state") == "refused" else []) + (["reader run"] if "refuses" in words.values() else [])))
            + "".join(f", {c} {words[c]} at {obs_cases[c]['stuck']['at']}" for c in cases if words[c] in cmp.NO_RETURN)
            + ("" if again is None else ", its log replayed" + (": the driver refuses it (expected)" if replayed is None else ""))
            + (f", {n} accepted by the design" if (n := sum("accepted" in d for d in observation["disagreements"])) else "")
            + (f", {len(odd)} unexpected" if odd else "") + (", each case read alone" if alone else "") + ", image "
            f"{'unchanged' if before == after_hash else 'CHANGED'}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("slug", nargs="+", help="more than one: their VM jobs share a boot (batch.py), and each is done before the next starts")
    ap.add_argument("--packing")
    ap.add_argument("--work", default="/root/corpus-observe")
    ap.add_argument("--unexpected", action="store_true", help="observe nothing: print what the last observation of the fixture shows that "
                    "neither a case nor the design expects, one line each, and exit 1 when there is any")
    ap.add_argument("--no-validate", action="store_true", help="leave the validation of the files written to the caller")
    a = ap.parse_args()
    if len(a.slug) == 1 or a.unexpected or os.environ.get("CORPUS_VM_SERVER"):
        return max(one(slug, a) for slug in a.slug)
    with batch.Server():
        return max(one(slug, a) for slug in a.slug)


def alone(slug):
    """Whether the fixture's boots are its own: its design says so (`"alone": true`: an image known to end or stain a boot), or the catalog expects one of
    its cases to hang or crash the kernel."""
    p = el.CATALOG / "designs" / f"{slug}.json"
    design = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}
    aimed = {c for s in design.get("steps") or [] if isinstance(s, dict) for c in s.get("case") or []}
    return design.get("alone") is True or any(w & set(cmp.NO_RETURN) for w in expected_words(aimed).values())


def one(slug, a):
    """Observe one fixture, or print what its last observation shows unexpected; the exit code."""
    try:
        el.use(formats.fs_of(slug))
        if a.unexpected:
            odd = json.loads((el.REPO / ".corpus-work" / el.FS / "observe" / f"{slug}.observation.json").read_text(encoding="utf-8")).get("unexpected") or []
            print("\n".join(odd), end="\n" if odd else "")
            return 1 if odd else 0
        run = lambda: observe(slug, a.packing or el.CATALOG / "packing.json", a.work, not a.no_validate)  # noqa: E731
        server = os.environ.get("CORPUS_VM_SERVER")
        said, late = None, []
        if server and not alone(slug):
            try:
                said = run()
            finally:
                late = batch.settled()
        if said is None or late:   # its boots are its own, as without a server
            if server:
                batch.settled(drop=True)
            if late:
                print(f"observe {slug}: observed again alone, a kernel line came after its job: {late[0]}", file=sys.stderr)
            os.environ.pop("CORPUS_VM_SERVER", None)
            try:
                said = run()
            finally:
                if server:
                    os.environ["CORPUS_VM_SERVER"] = server
        print(said, flush=True)
        return 0
    except (el.Fatal, fl.Fatal, tl.Fatal) as e:
        print(f"observe {slug}: {e}", flush=True)
        return 1
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as e:
        traceback.print_exc()   # where it failed: an I/O error on a sidecar of gigabytes names only the file
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
