#!/usr/bin/env bash
# fetch-sources.sh - fetch the pinned source trees listed in catalog/ext4/sources.json into a cache.
#
# Run:   .claude/skills/corpus-ext4/scripts/fetch-sources.sh [--sources FILE] [--tag TAG [--source NAME]] [--archive RELEASE]
# Needs: bash (Git Bash on Windows is fine), git >= 2.30, python3 (or python) for JSON, network for first fetch.
# Cache: ${CORPUS_SRC:-$HOME/.cache/corpus-src}/<name>/<tag>
#
# Default: for every git source, clone (blobless, sparse) at its tag, or - if the target exists - verify
#   the tag and extend the sparse set; fail if any listed path is missing at the tag; write the resolved
#   `commit` and `history_from` back into the sources file (no other field is touched).
# --tag TAG: fetch TAG of a source (--source NAME, default: every git source) into the cache for the
#   version survey, with the same paths; sources.json is not changed.
# --archive RELEASE: not implemented (exit 2).
# Exit codes: 0 ok, 1 failure (missing path, wrong tag, git error), 2 not implemented / bad usage.
set -euo pipefail
export MSYS_NO_PATHCONV=1 MSYS2_ARG_CONV_EXCL='*'

# native Windows git/python cannot read /c/... style paths (path conversion is off): use C:/... when cygpath exists
pypath() { if command -v cygpath >/dev/null 2>&1; then cygpath -m "$1"; else printf '%s' "$1"; fi; }
here=$(cd "$(dirname "$0")" && pwd)
repo_root=$(cd "$here/../../../.." && pwd)   # .claude/skills/corpus-ext4/scripts
sources="$repo_root/catalog/ext4/sources.json"
cache=$(pypath "${CORPUS_SRC:-$HOME/.cache/corpus-src}")
only_tag=""; only_source=""

die() { echo "fetch-sources: $*" >&2; exit 1; }
py=$(command -v python3 || command -v python) || die "python3 or python is required"

while [ $# -gt 0 ]; do
  case "$1" in
    --sources) sources="$2"; shift 2 ;;
    --tag) only_tag="$2"; shift 2 ;;
    --source) only_source="$2"; shift 2 ;;
    --archive) echo "fetch-sources: --archive is not implemented" >&2; exit 2 ;;
    *) echo "fetch-sources: unknown argument $1" >&2; exit 2 ;;
  esac
done
[ -f "$sources" ] || die "sources file not found: $sources"

# One line per git source: name<TAB>repo<TAB>tag ; then one line per path: P<TAB>path
list=$("$py" -I - "$(pypath "$sources")" <<'PY'
import json, sys
sys.stdout.reconfigure(newline=chr(10))
for s in json.load(open(sys.argv[1], encoding="utf-8")):
    if s.get("kind") != "git":
        continue
    print("S\t%s\t%s\t%s" % (s["name"], s["repo"], s["tag"]))
    for p in s["paths"]:
        print("P\t%s" % p)
PY
) || die "cannot read $sources"
# (python output is forced to LF below)

process() { # name repo tag paths-file
  local name=$1 repo=$2 tag=$3 pf=$4
  local dir="$cache/$name/$tag"
  mkdir -p "$cache/$name"
  if [ -d "$dir/.git" ]; then
    echo "[$name] reusing $dir"
    local have; have=$(git -C "$dir" rev-parse "refs/tags/$tag^{commit}" 2>/dev/null) \
      || die "$dir has no tag $tag"
    [ "$(git -C "$dir" rev-parse HEAD)" = "$have" ] || die "$dir is not checked out at $tag"
  else
    echo "[$name] cloning $repo at $tag"
    git clone --branch "$tag" --filter=blob:none --sparse "$repo" "$dir" >&2 || die "clone failed: $name $tag"
  fi
  # sparse set (patterns: /dir/ and /file); a non-sparse clone already has everything
  if [ "$(git -C "$dir" config --bool core.sparseCheckout 2>/dev/null || echo false)" = "true" ]; then
    sed 's#^#/#' "$pf" | git -C "$dir" sparse-checkout set --no-cone --stdin >&2 || die "sparse-checkout failed: $name"
  fi
  # every path must exist at the tag and in the working tree
  local missing=0 p
  while IFS= read -r p; do
    git -C "$dir" cat-file -e "refs/tags/$tag^{commit}:${p%/}" 2>/dev/null \
      || { echo "[$name] missing at $tag: $p" >&2; missing=1; continue; }
    [ -e "$dir/${p%/}" ] || { echo "[$name] not checked out: $p" >&2; missing=1; }
  done < "$pf"
  [ $missing -eq 0 ] || die "$name: listed paths missing"
  # report: commit, history_from
  commit=$(git -C "$dir" rev-parse HEAD)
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
}

# Parse the list in bash, one source at a time.
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
cur=""; found=0; results="$tmp/results.tsv"; : > "$results"
flush() {
  [ -n "$cur" ] || return 0
  IFS=$'\t' read -r name repo tag <<< "$cur"
  if [ -n "$only_tag" ]; then
    if [ -n "$only_source" ] && [ "$only_source" != "$name" ]; then return 0; fi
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
  "$py" -I - "$(pypath "$sources")" "$(pypath "$results")" <<'PY'
import re, sys
path, res = sys.argv[1], sys.argv[2]
text = open(path, encoding="utf-8").read()
for line in open(res, encoding="utf-8"):
    name, commit, hist = line.rstrip("\n").split("\t")
    m = re.search(r'"name":\s*"%s"' % re.escape(name), text)
    if not m:
        sys.exit("source %s not found" % name)
    head, tail = text[:m.start()], text[m.start():]
    nxt = re.search(r'\n\s*\{"name"', tail[1:])
    cut = nxt.start() + 1 if nxt else len(tail)
    blk, rest = tail[:cut], tail[cut:]
    for key, val in (("commit", commit), ("history_from", hist)):
        blk, n = re.subn(r'("%s":\s*")[^"]*(")' % key, lambda mm: mm.group(1) + val + mm.group(2), blk, count=1)
        if n != 1:
            sys.exit("field %s not found for %s" % (key, name))
    text = head + blk + rest
open(path, "w", encoding="utf-8", newline="").write(text)
PY
fi
echo "fetch-sources: done"
