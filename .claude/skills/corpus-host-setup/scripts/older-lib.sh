# Sourced by the older-release scripts and lib.sh: the table older.tsv and what it installs. Needs TOOLSDIR, ROOT.
OLDSRC=$ROOT/src/older
older_table() { tr -d '\r' <"$here/older.tsv" | grep -v '^#'; }   # kind name version formats tag commit extra

# older_rows <fs>: the env rows of the installed older releases of a format. A release that is not installed is left out;
# one installed from something else than the table's commit fails.
older_rows() {
  older_table | while IFS='	' read -r kind name ver fss tag commit extra; do
    case ",$fss," in *",$1,"*) ;; *) continue ;; esac
    if [ "$kind" = tool ]; then d=$TOOLSDIR/$name-$ver; else d=$ROOT/kernels/linux-$ver-all; fi
    [ -f "$d/.built" ] || continue
    built=$(head -1 "$d/.built")
    [ "$built" = "$commit" ] || { echo "$d was built from $built, the table says $commit" >&2; exit 1; }
    if [ "$kind" = tool ]; then printf '%s@%s\t%s\t%s\t%s\n' "$name" "$ver" "$ver" "$d" "$commit"
    else printf 'linux@%s\t%s\tgit:%s\t%s\t%s\n' "$ver" "$ver" "$commit" "$d" "$(sed -n 2p "$d/.built")"; fi
  done
}
