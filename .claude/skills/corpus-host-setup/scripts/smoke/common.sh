# Head of every guest job (smoke.sh sets FS): the tools are the ones env-$FS.tsv names, each reporting its row's version.
set -e
ENVF=/opt/corpus/env-$FS.tsv
row() { awk -F'\t' -v n="$1" -v c="$2" '$1 == n { print $c }' "$ENVF"; }
tool() {   # tool <name>: the install prefix of its row
  d=$(row "$1" 3); [ -n "$d" ] || { echo "no $1 row in $ENVF" >&2; exit 1; }; echo "$d"
}
ver() {   # ver <name> <command...>: the command's output must name the row's version
  n=$1; shift; v=$(row "$n" 2); out=$("$@" 2>&1) || true
  echo "$out" | grep -qwF -- "$v" || { echo "$1 does not report $n $v: $out"; exit 1; }
}
