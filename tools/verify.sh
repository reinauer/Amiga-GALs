#!/bin/zsh
# Verify that CUPL sources reproduce the original JEDEC dumps.
#
#   tools/verify.sh [dir ...]      (default: every directory with a verify.lst)
#
# Each verify.lst line is:   <source.pld> <cupl device> <reference.jed>
# The source is compiled with cupl for the given device (its own Device
# statement, if any, is removed) and compared with the reference: first fuse by fuse (ignoring the
# header, the user signature and product terms that can never be true), then,
# if the fuses differ, functionally with tools/jedeq.py.
#
# Result per line: SAME (fuse-identical), EQUIV (same logic, different fuse
# layout), DIFF or FAIL.  Exit status is non-zero if anything is DIFF/FAIL.

T=${0:A:h}
root=${0:A:h:h}
dirs=( "$@" )
(( ${#dirs} )) || dirs=( ${${(f)"$(find $root -name verify.lst | sort)"}:h} )
bad=0
for d in $dirs; do
  d=${d:A}
  [ -f $d/verify.lst ] || continue
  while read -r pld dev ref rest; do
    [[ -z $pld || $pld = \#* ]] && continue
    if [[ ! -f $d/$pld || ! -f $d/$ref ]]; then
      echo "FAIL   ${d#$root/}/$pld vs $ref: file missing"; bad=1; continue
    fi
    tmp=$(mktemp -d)
    # drop the source's Device statement; the device is given on the command line
    perl -ne 'print unless /^\s*device\s+[^;]*;/i' "$d/$pld" > $tmp/src.pld
    ( cd $tmp && cupl -j $dev src.pld > log 2>&1 )
    out=( $tmp/*.jed(N) )
    label="${d#$root/}/$pld ($dev) vs $ref"
    if (( ${#out} == 0 )); then
      echo "FAIL   $label: $(grep -E '^\[|rror' $tmp/log | head -2 | tr '\n' ' ')"; bad=1
    elif python3 -I $T/jedcmp.py $out[1] "$d/$ref" > /dev/null; then
      echo "SAME   $label"
    elif r=$(python3 -I $T/jedeq.py $out[1] "$d/$ref"); then
      echo "EQUIV  $label"
    else
      echo "DIFF   $label: $r"; bad=1
    fi
    rm -rf $tmp
  done < $d/verify.lst
done
exit $bad
