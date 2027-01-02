#!/bin/sh
# Builds job.exe with Open Watcom (Linux tools of the snapshot) and prints what it asks of Windows.
#   build.sh OUTDIR
set -e
here=$(cd "$(dirname "$0")" && pwd); out=$1; mkdir -p "$out"
src=${CORPUS_SRC:-$(ls -d "$HOME/.cache/corpus-src" /mnt/c/Users/*/.cache/corpus-src 2>/dev/null | head -1)}
export WATCOM=${WATCOM:-$src/open-watcom/2026-12-05/root}
export PATH="$WATCOM/binl64:$PATH" INCLUDE="$WATCOM/h:$WATCOM/h/nt"
cd "$out"
wcc386 -q -bt=nt -3s -os -s -zl -zls -wx -fo=job.obj "$here/job.c"
wlink option quiet format windows nt runtime windows=4.0 option start=_entry option nodefaultlibs option map=job.map \
  name job.exe file job.obj library "$WATCOM/lib386/nt/kernel32.lib" library "$WATCOM/lib386/nt/advapi32.lib" \
  library "$WATCOM/lib386/nt/clib3s.lib"   # only its 64-bit arithmetic; the import check shows if more came in
python3 -I "$here/imports.py" job.exe
sha256sum job.exe
