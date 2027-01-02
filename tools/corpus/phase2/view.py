#!/usr/bin/env python3
"""The view alone, for a fixture that is observed already: what observe.py would write as <slug>.view.jsonl, without observing anything
else, so that no dump, tally, word or image of the fixture changes.

Usage (in WSL as root, from the repository root):
    python3 tools/corpus/phase2/view.py <slug>... [--work /root/corpus-view] [--keep-log DIR]

Per fixture: the disks are unpacked from the image store into copies; the format's replayed_options gets the volume facts of the
unpacked disk (tally.file_facts, as observe), and where they give None view_options opens it. A copy is opened in the build VM with
those options, as observe does it (the build's keys, contents check and design limits), and the view is written. The manifest gets the
view's new entry, and nothing else in it changes; the observation, when there is one, gets the boot's kernel lines alone
(`kernel_log.replayed` of a replay, else `kernel_log.view`).
--keep-log writes the driver's lines of that boot to DIR/<slug>.kernel.txt.

Prints one line per fixture, and one per content problem. Exit 0 when every fixture ran, else 1."""
import argparse
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import contents  # noqa: E402
import envlib as el  # noqa: E402
import formats  # noqa: E402
import observe as ob  # noqa: E402
import undamaged  # noqa: E402
sys.path.insert(0, str(el.COMMON))
import fixturelib as fl  # noqa: E402
import replay as rp  # noqa: E402
import tally as tl  # noqa: E402


def manifest_with(manifest, entry):
    """`manifest` with `entry` as its view; the rest as it was. The same bytes keep what the old entry says of its publication."""
    old = manifest["views"][0]
    if "published" in old and all(old.get(k) == entry[k] for k in ("file", "bytes", "sha256")):
        entry = dict(entry, published=old["published"])
    return dict(manifest, views=[entry])


def driver_lines(dmesg):
    """The file system's lines of the boot, the informational ones too: what says that a recovery ran."""
    start = next((i for i, x in enumerate(dmesg) if formats.KMSG_MARK in x), -1)
    return [x for x in dmesg[start + 1:] if re.search(r"EXT[234]-fs|JBD2|jbd2|XFS|fscrypt|I/O error", x)]


def write_json(path, value):
    """`value` in place of the JSON file `path`, with the file's own indentation."""
    with open(path, encoding="utf-8") as f:
        f.readline()
        second = f.readline()
    fl.atomic_write_text(path, json.dumps(value, indent=len(second) - len(second.lstrip(" ")) or 2, ensure_ascii=False) + "\n")


def view(slug, work, keep_log=None):
    began = time.monotonic()
    el.use(formats.fs_of(slug))
    fs, fmt = el.FS, el.FMT
    folder = el.REPO / "images" / fs
    img = ob.fixture_image(folder, slug)
    owner = fl.image_owner(img.name)
    manifest_path = folder / f"{slug}.manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    build = json.loads((folder / f"{slug}.build.json").read_text(encoding="utf-8"))
    made = json.loads((folder / f"{owner}.build.json").read_text(encoding="utf-8")) if owner != slug else build
    seed = fl.content_seed(made, owner)
    fl.use_drives(made, img)
    cases = fl.aimed_cases(build) or fl.aimed_cases(made)
    mount, mtype = fl.log_mount(made)
    how = ["--type", mtype] if mtype not in (None, fmt.MOUNT_TYPE) else []
    design_path = el.CATALOG / "designs" / f"{owner}.json"
    design = json.loads(design_path.read_text(encoding="utf-8")) if design_path.is_file() else {}
    el.TOOL_LIMIT = design.get("tool_limit", formats.TOOL_LIMIT)
    if design.get("folder_limit"):
        how += ["--folder-limit", str(design["folder_limit"])]
    keys = folder / f"{slug}.keys.json"
    keys_args = ["--keys", str(keys)] if keys.is_file() else []
    wdir = undamaged.empty(Path(work) / slug)
    for k in ("a", "p"):
        (wdir / k).mkdir()
    fmt.missing = fl.missing_devices(made)
    stored = [img, *el.sibling_disks(img)]
    listed = {e["file"]: e["sha256"] for e in manifest["images"]}

    def unchanged():
        for f in stored:
            if fl.sha256_file(f) != listed[f.name]:
                raise el.Fatal(f"{f.name} is not the image of the manifest (SHA-256)")
    unchanged()
    for f in stored:
        fl.unpack_image(f, wdir / "a" / fl.work_name(f.name))
    disk = wdir / "a" / fl.work_name(img.name)
    roles = [tl.sibling_role(fs, made, i) for i in range(1, len(stored))]
    facts = tl.file_facts(tl.plugin(fs), disk, [(p, r) for p, r in zip(el.sibling_disks(disk), roles)])
    again = fmt.replayed_options(facts["volume"], mount)
    options = again if again is not None else fmt.view_options(mount)
    for f in (wdir / "a").iterdir():
        subprocess.run(["cp", "--sparse=always", str(f), str(wdir / "p" / f.name)], check=True)
    copy = wdir / "p" / disk.name
    refusal, breaks = design.get("refusal"), design.get("break_steps")
    el.UNBROKEN = None
    if refusal:   # as observe: the text is the volume's doing when the volume before the break opens beside it
        before_break = undamaged.unbroken_disk(made, undamaged.empty(wdir / "unbroken"), breaks)
        el.UNBROKEN = (refusal, before_break)
        how += ["--refusal", refusal]
        subprocess.run(["cp", "--sparse=always", str(before_break), str(copy.with_name(copy.name.replace("-img0.", "-img1.")))], check=True)
    args = [*(["--as-given", "--opts", ",".join(again)] if again is not None else ["--opts", ",".join(mount)]), *how]
    if fl.log_notes(made, contents.MARK):
        ran = [e["argv"] for _, x in rp.recipe(made)[1] for e in (x if isinstance(x, list) else [x])]
        want, content_problems = contents.expected(ran, design, seed)
        (wdir / "contents.json").write_text(json.dumps({"files": want}, ensure_ascii=False), encoding="utf-8", errors="backslashreplace")
        args += ["--contents", wdir / "contents.json"]
    else:
        content_problems = []

    said, skip, places, since = "", [], set(), time.time()
    while True:   # an access that the kernel does not come back from is left out of the next try (observe's view_job)
        try:
            res = el.vm_job(copy, ["view", *args, "--seed", seed, *(["--skip", json.dumps(skip)] if skip else []), *keys_args],
                            work=wdir, label="vm-view", known=places)
            break
        except el.Stuck as e:
            places.add(e.place)
            if not (e.at == "access" and (e.object or "").startswith("/")) or len(skip) == ob.SKIPS:
                res = {"view": [], "volume": {"label": None, "uuid": None, "state": e.word}, "dmesg": e.lines, "uname": e.uname or el.kernel()}
                break
            skip.append({"object": e.object, "op": e.op, "word": e.word})
        except el.Fatal as e:
            if not getattr(e, "refused", False):
                raise
            said = f", the driver refuses it: {e}"
            if not ob.refusal_expected(cases, design, fmt.NO_MOUNT):
                said += " (NOT EXPECTED: neither the design nor a case's `expected` says `refuses`)"
            res = dict(e.result, view=[], volume={"label": None, "uuid": None, "state": "refused"})
            break
    linux = next((d["version"] for d in manifest["dependencies"] if d["name"] == "linux"), None)
    if res["uname"] != linux:
        raise el.Fatal(f"this kernel is {res['uname']}, the fixture was observed with {linux}")
    vol = ob.volume_record(fs, res["volume"], disk.stat().st_size)
    lines = sorted(res["view"], key=lambda d: d["path"].encode("utf-8", "surrogatepass"))
    if again is not None:
        vol, lines = fmt.without_run_values(vol, lines, since, time.time(), fmt.built_at(made))
    else:
        ob.no_replay(res["dmesg"], "view")
    name = f"{slug}.view.jsonl"
    rows = formats.view_rows(fmt, el, disk, {"fixture": slug, "volume": vol}, [ob.ordered(x) for x in lines])
    fl.write_lines(folder / name, (json.dumps(x, ensure_ascii=False) + "\n" for x in rows))
    entry = fl.file_entry(folder / name, driver="linux", mount=list(options), **({"keys": keys.name} if keys_args else {}))
    write_json(manifest_path, manifest_with(manifest, entry))
    obs_path = el.REPO / ".corpus-work" / fs / "observe" / f"{slug}.observation.json"
    if obs_path.is_file():
        obs = json.loads(obs_path.read_text(encoding="utf-8"))
        obs.setdefault("kernel_log", {})["replayed" if again is not None else "view"] = el.kernel_problems(res["dmesg"])
        write_json(obs_path, obs)
    if keep_log:
        Path(keep_log).mkdir(parents=True, exist_ok=True)
        fl.atomic_write_text(Path(keep_log) / f"{slug}.kernel.txt", "".join(x + "\n" for x in driver_lines(res["dmesg"])))
    content_problems = content_problems + (res.get("content") or [])
    unchanged()
    fl.validate_written([folder / name, manifest_path] + ([obs_path] if obs_path.is_file() else []), "view")
    shutil.rmtree(wdir)
    return "\n".join([f"view {slug}: {','.join(options)}{'' if again is None else ', its log replayed'}, {len(lines)} entries, {time.monotonic() - began:.0f} s{said}"]
                     + [f"  content: {x}" for x in content_problems])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("slug", nargs="+")
    ap.add_argument("--work", default="/root/corpus-view")
    ap.add_argument("--keep-log")
    a = ap.parse_args()
    code = 0
    for slug in a.slug:
        try:
            print(view(slug, a.work, a.keep_log), flush=True)
        except (el.Fatal, fl.Fatal, tl.Fatal, OSError, ValueError, KeyError, subprocess.CalledProcessError) as e:
            print(f"view {slug}: {e}", flush=True)
            code = 1
    return code


if __name__ == "__main__":
    sys.exit(main())
