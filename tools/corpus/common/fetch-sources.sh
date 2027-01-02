#!/usr/bin/env bash
# fetch-sources.sh - fetch the pinned source trees listed in catalog/<fs>/sources.json into a cache.
#
# Run:   tools/corpus/common/fetch-sources.sh --fs FS [--sources FILE] [--source NAME] [--tag TAG]
# Needs: bash (Git Bash on Windows is fine), git >= 2.30, python3 (or python) for JSON, network for first fetch.
# Cache: ${CORPUS_SRC:-$HOME/.cache/corpus-src}/<name>/<tag>, shared by every catalog: a tree that two catalogs read (same name and
#   tag) is one checkout, and its sparse set is the union of the paths of every catalog that fetched it.
#
# --fs FS: the catalog (required); --sources defaults to catalog/<fs>/sources.json.
# Default: for every git source, clone (blobless, sparse) at its tag, or - if the target exists - verify
#   the tag and add this catalog's paths to the sparse set (existing paths stay); fail if any listed path is missing at the tag; write the resolved
#   `commit` and `history_from` back into the sources file (no other field is touched).
# --source NAME: only that source, in either mode; several may run at once, one per source (writing the sources file is locked).
# Every network step is tried three times, with a pause between.
# --tag TAG: fetch TAG of a source (default: every git source) into the cache for the
#   version survey, with the same paths; sources.json is not changed. A new tree gets that one commit only, no history
#   (Linux: 250 MB instead of 3.5 GB per release), and only the listed paths as files: a full checkout of some Linux releases fails on
#   Windows (aux.c). A listed path that the release does not have is reported, not an error. The default mode adds the history when a catalog pins that tag.
# Only git sources are fetched; a catalog without any (spec-only) exits 0 with nothing to fetch. One lock per checkout (<dir>.lock).
# Exit codes: 0 ok, 1 failure (missing path, wrong tag, git error, lock timeout), 2 bad usage.
set -euo pipefail
export MSYS_NO_PATHCONV=1 MSYS2_ARG_CONV_EXCL='*'

# native Windows git/python cannot read /c/... style paths (path conversion is off): use C:/... when cygpath exists
pypath() { if command -v cygpath >/dev/null 2>&1; then cygpath -m "$1"; else printf '%s' "$1"; fi; }
here=$(cd "$(dirname "$0")" && pwd)
repo_root=$(cd "$here/../../.." && pwd)   # tools/corpus/common
fs=""; sources=""
cache=$(pypath "${CORPUS_SRC:-$HOME/.cache/corpus-src}")
only_tag=""; only_source=""

die() { echo "fetch-sources: $*" >&2; exit 1; }
py=$(command -v python3 || command -v python) || die "python3 or python is required"

while [ $# -gt 0 ]; do
  case "$1" in
    --fs) fs="$2"; shift 2 ;;
    --sources) sources="$2"; shift 2 ;;
    --tag) only_tag="$2"; shift 2 ;;
    --source) only_source="$2"; shift 2 ;;
    *) echo "fetch-sources: unknown argument $1" >&2; exit 2 ;;
  esac
done
[ -n "$fs" ] || { echo "fetch-sources: --fs FS is required" >&2; exit 2; }
[ -n "$sources" ] || sources="$repo_root/catalog/$fs/sources.json"
[ -f "$sources" ] || die "sources file not found: $sources"

# One line per git source: name<TAB>repo<TAB>tag ; then one line per path: P<TAB>path
# (sources.json is {"authority", "sources": [...], ...}; a bare list of sources is accepted too)
list=$("$py" -I - "$(pypath "$sources")" <<'PY'
import json, sys
sys.stdout.reconfigure(newline=chr(10))
d = json.load(open(sys.argv[1], encoding="utf-8"))
for s in (d.get("sources", []) if isinstance(d, dict) else d):
    if s.get("kind") != "git":
        continue
    print("S\t%s\t%s\t%s" % (s["name"], s["repo"], s["tag"]))
    for p in s["paths"]:
        print("P\t%s" % p)
PY
) || die "cannot read $sources"
if [ -n "$only_source" ] && ! grep -qF "S"$'\t'"$only_source"$'\t' <<< "$list"; then   # a document or an archive is fetched by hand
  "$py" -I - "$(pypath "$sources")" "$only_source" <<'PY' || die "no source named $only_source in $sources"
import json, sys
d = json.load(open(sys.argv[1], encoding="utf-8"))
sys.exit(not any(s.get("name") == sys.argv[2] for s in (d.get("sources", []) if isinstance(d, dict) else d)))
PY
  echo "fetch-sources: $only_source is not a git source: nothing to fetch"; exit 0
fi
if [ -z "$list" ]; then echo "fetch-sources: no git sources in $sources: nothing to fetch"; exit 0; fi

# try CMD...: up to three times (FETCH_PAUSE seconds, then twice that, between); a failed clone removes what it made itself
try() {
  local n pause=${FETCH_PAUSE:-20}
  for n in 1 2 3; do
    "$@" && return 0
    [ $n -eq 3 ] || { echo "[retry] attempt $n failed: ${*:1:4} ..." >&2; sleep $((pause * n)); }
  done
  return 1
}
held=""   # the checkout lock this process holds
release_lock() { [ -z "$held" ] || rmdir "$held" 2>/dev/null || true; held=""; }
take_lock() { # dir: one fetcher per checkout (two catalog sessions may fetch the same tag)
  local n=0
  until mkdir "$1.lock" 2>/dev/null; do
    [ -d "$1.lock" ] || die "cannot create $1.lock (check the cache path and permissions)"
    # a first clone of a large tree takes long: wait up to an hour for the other fetch
    n=$((n + 1)); [ $n -le 1800 ] || die "$1 is locked by another fetch (remove $1.lock if no fetch is running)"
    [ $n -ne 1 ] || echo "[lock] waiting for $1.lock" >&2
    sleep 2
  done
  held="$1.lock"
}
process() { # name repo tag paths-file
  local name=$1 repo=$2 tag=$3 pf=$4
  local dir="$cache/$name/$tag"
  mkdir -p "$cache/$name"
  take_lock "$dir"
  if [ -d "$dir/.git" ]; then
    echo "[$name] reusing $dir"
    local have; have=$(git -C "$dir" rev-parse "refs/tags/$tag^{commit}" 2>/dev/null) \
      || die "$dir has no tag $tag"
    [ "$(git -C "$dir" rev-parse HEAD)" = "$have" ] || die "$dir is not checked out at $tag"
    if [ -z "$only_tag" ] && [ "$(git -C "$dir" rev-parse --is-shallow-repository)" = true ]; then
      echo "[$name] adding the history to $dir"
      git -C "$dir" config remote.origin.fetch "+refs/tags/$tag:refs/tags/$tag"
      try git -C "$dir" fetch --unshallow --tags --filter=blob:none origin >&2 || die "fetching the history failed: $name $tag"
    fi
  else
    echo "[$name] cloning $repo at $tag"
    local how=(--filter=blob:none --sparse); [ -z "$only_tag" ] || how=(--depth 1 --no-checkout)
    # one branch or tag: other branches may differ only in case, which Windows cannot store as refs
    try git clone --single-branch "${how[@]}" --branch "$tag" "$repo" "$dir" >&2 || die "clone failed: $name $tag"
    [ -n "$only_tag" ] || git -C "$dir" config corpus.tagsPending true
  fi
  # the other tags, for `@tag` pointers; also after a run that stopped between the clone and this
  if [ "$(git -C "$dir" config --bool corpus.tagsPending 2>/dev/null || true)" = true ]; then
    try git -C "$dir" fetch --filter=blob:none origin "+refs/tags/*:refs/tags/*" >&2 || die "fetching the tags failed: $name $tag"
    git -C "$dir" config --unset corpus.tagsPending
  fi
  # sparse set (patterns: /dir/ and /file); a non-sparse clone already has everything
  if [ "$(git -C "$dir" config --bool core.sparseCheckout 2>/dev/null || echo false)" = "true" ]; then
    # union with the patterns already set: another catalog may share this checkout
    { git -C "$dir" sparse-checkout list 2>/dev/null || true; sed 's#^#/#' "$pf"; } | awk 'NF && !seen[$0]++' > "$tmp/sparse"
    set_sparse() { git -C "$dir" sparse-checkout set --no-cone --stdin < "$tmp/sparse" >&2; }
    try set_sparse || die "sparse-checkout failed: $name"
  else
    # a tree without a checkout: export the listed paths it lacks (those missing at the tag are reported below);
    # without --worktree-attributes git loads the whole tree first and stops at aux.c
    local q want=()
    while IFS= read -r q; do
      [ ! -e "$dir/${q%/}" ] && git -C "$dir" cat-file -e "refs/tags/$tag^{commit}:${q%/}" 2>/dev/null && want+=("${q%/}")
    done < "$pf"
    [ ${#want[@]} -eq 0 ] || git -C "$dir" archive --worktree-attributes --format=tar "refs/tags/$tag" -- "${want[@]}" | (cd "$dir" && tar -xf -) \
      || die "exporting the listed paths failed: $name"
  fi
  # every path must exist at the tag and in the working tree
  local missing=0 p
  while IFS= read -r p; do
    git -C "$dir" cat-file -e "refs/tags/$tag^{commit}:${p%/}" 2>/dev/null \
      || { echo "[$name] missing at $tag: $p" >&2; [ -n "$only_tag" ] || missing=1; continue; }   # an older release may lack a path
    [ -e "$dir/${p%/}" ] || { echo "[$name] not checked out: $p" >&2; missing=1; }
  done < "$pf"
  [ $missing -eq 0 ] || die "$name: listed paths missing"
  # report: commit, history_from
  commit=$(git -C "$dir" rev-parse HEAD)
  if [ -n "$only_tag" ]; then echo "[$name] commit $commit"; release_lock; return 0; fi   # a survey tree may have no history
  # several root commits (merged histories): history_from is the oldest one by commit date
  local root best="" best_ts=""
  for root in $(git -C "$dir" rev-list --max-parents=0 HEAD); do
    local ts; ts=$(git -C "$dir" show -s --format=%ct "$root")
    if [ -z "$best" ] || [ "$ts" -lt "$best_ts" ]; then best=$root; best_ts=$ts; fi
  done
  [ -n "$best" ] || die "$name: no root commit"
  local desc; desc=$(git -C "$dir" describe --contains --tags "$best" 2>/dev/null) || die "$name: no tag contains root $best"
  desc=${desc%%[~^]*}
  history_from="$desc (root ${best:0:12}, committed $(git -C "$dir" show -s --format=%cs "$best"))"
  echo "[$name] commit $commit"; echo "[$name] history_from $history_from"
  release_lock
}

# Parse the list in bash, one source at a time.
tmp=$(mktemp -d); trap 'release_lock; rm -rf "$tmp"' EXIT
cur=""; found=0; results="$tmp/results.tsv"; : > "$results"
flush() {
  [ -n "$cur" ] || return 0
  IFS=$'\t' read -r name repo tag <<< "$cur"
  if [ -n "$only_source" ] && [ "$only_source" != "$name" ]; then return 0; fi
  if [ -n "$only_tag" ]; then
    tag=$only_tag
  fi
  found=1
  process "$name" "$repo" "$tag" "$tmp/paths"
  [ -n "$only_tag" ] || printf '%s\t%s\t%s\n' "$name" "$commit" "$history_from" >> "$results"
}
while IFS=$'\t' read -r kind a b c; do
  if [ "$kind" = S ]; then flush; cur="$a"$'\t'"$b"$'\t'"$c"; : > "$tmp/paths"
  else echo "$a" >> "$tmp/paths"; fi
done <<< "$list"
flush
[ $found -eq 1 ] || die "no matching git source"

if [ -z "$only_tag" ]; then
  take_lock "$sources"
  "$py" -I - "$(pypath "$sources")" "$(pypath "$results")" <<'PY'
import json, sys
path, res = sys.argv[1], sys.argv[2]
text = open(path, encoding="utf-8", newline="").read()


def skip_ws(t, i):
    while t[i] in " \t\r\n":
        i += 1
    return i


def end_of(t, i):
    """index just past the JSON value that starts at i"""
    if t[i] == '"':
        i += 1
        while t[i] != '"':
            i += 2 if t[i] == "\\" else 1
        return i + 1
    if t[i] in "{[":
        depth = 0
        while True:
            c = t[i]
            if c == '"':
                i = end_of(t, i)
                continue
            depth += c in "{[" ; depth -= c in "}]"
            i += 1
            if depth == 0:
                return i
    while t[i] not in ",}] \t\r\n":
        i += 1
    return i


def children(t, i):
    """[(key or None, value start, value end)] of the object or array that starts at i"""
    out, obj = [], t[i] == "{"
    i = skip_ws(t, i + 1)
    while t[i] not in "}]":
        key = None
        if obj:
            ke = end_of(t, i)
            key = json.loads(t[i:ke])
            i = skip_ws(t, skip_ws(t, ke) + 1)
        ve = end_of(t, i)
        out.append((key, i, ve))
        i = skip_ws(t, ve)
        if t[i] == ",":
            i = skip_ws(t, i + 1)
    return out


root = skip_ws(text, 0)
if text[root] == "{":
    arr = next(((s, e) for k, s, e in children(text, root) if k == "sources"), None)
    if arr is None:
        sys.exit("no sources array in " + path)
    arr = arr[0]
else:
    arr = root
for line in open(res, encoding="utf-8"):
    name, commit, hist = line.rstrip("\n").split("\t")
    for _, s, e in children(text, arr):
        if text[s] != "{":
            continue
        obj = json.loads(text[s:e])
        if obj.get("name") == name and obj.get("kind") == "git":
            break
    else:
        sys.exit("git source %s not found in %s" % (name, path))
    edits = []
    tag_end = [ve for k, vs, ve in children(text, s) if k == "tag"]
    if len(tag_end) != 1:
        sys.exit("field tag not found for %s" % name)
    line_start = text.rfind("\n", 0, tag_end[0]) + 1
    indent = text[line_start:len(text) - len(text[line_start:].lstrip(" \t"))]
    added = ""
    for key, val in (("commit", commit), ("history_from", hist)):
        hit = [(vs, ve) for k, vs, ve in children(text, s) if k == key]
        if len(hit) > 1:
            sys.exit("field %s twice for %s" % (key, name))
        if hit:
            edits.append((hit[0][0], hit[0][1], json.dumps(val, ensure_ascii=False)))
        else:   # a new source: add the field after its tag
            added += ",\n%s%s: %s" % (indent, json.dumps(key), json.dumps(val, ensure_ascii=False))
    if added:
        edits.append((tag_end[0], tag_end[0], added))
    for vs, ve, new in sorted(edits, reverse=True):
        text = text[:vs] + new + text[ve:]
open(path, "w", encoding="utf-8", newline="").write(text)
PY
  release_lock
fi
echo "fetch-sources: done"