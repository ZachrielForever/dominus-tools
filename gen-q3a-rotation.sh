#!/usr/bin/env bash
BASEQ3="$HOME/gameservers/data/q3a/baseq3"
OUT="$HOME/gameservers/data/q3a/rotation.cfg"

# Loop each pk3 individually (unzip -Z1 only accepts ONE archive per call)
find "$BASEQ3" -maxdepth 1 -name '*.pk3' | while read -r pk; do
  unzip -Z1 "$pk" 2>/dev/null
done | grep -Ei '\.bsp$' \
  | sed -E 's|.*/||; s|\.bsp$||i' \
  | sort -u | shuf > /tmp/q3maps-all

total=$(wc -l < /tmp/q3maps-all)
[ "$total" -eq 0 ] && { echo "ERROR: No maps found!"; exit 1; }

i=0
{
  while read -r m; do
    case "$m" in
      *ctf*) gt=4 ;;
      *tourney*|*1v1*|*duel*) gt=1 ;;
      *) gt=0 ;;
    esac
    n=$((i+1)); [ $n -ge $total ] && n=0
    echo "set m$i \"set g_gametype $gt; map $m; set nextmap vstr m$n\""
    i=$((i+1))
  done < /tmp/q3maps-all
  echo "set nextmap vstr m0"
} > "$OUT"
echo "Rotation written: $OUT ($total maps)"
