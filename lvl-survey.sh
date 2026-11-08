#!/usr/bin/env bash
# lvl-survey.sh — metadata-only census of ..::LvL (no downloads)
# Usage: ./lvl-survey.sh [start] [end] [step]
set -u
UA="Mozilla/5.0 (X11; Linux x86_64; rv:156.0) Gecko/20100101 Firefox/156.0"
OUT="$HOME/gameservers/stockpile/q3a"
CSV="$OUT/survey.csv"
START=${1:-1}
END=${2:-2600}
STEP=${3:-1}

mkdir -p "$OUT"
[[ -f "$CSV" ]] || echo "id,filename,size,unit" > "$CSV"

for id in $(seq "$START" "$STEP" "$END"); do
    page="/tmp/lvl_s_$id.html"
    curl -s --max-time 30 -A "$UA" "https://lvlworld.com/download/id:$id" -o "$page"

    fname=$(grep -o 'Filename:</div><div class="mapDlTxtRight">[^<]*' "$page" \
            | sed 's/.*>//' | tr -d ' ')
    fseg=$(grep -o 'Filesize:</div><div class="mapDlTxtRight">[0-9.]* <span title="[^"]*">[KM]iB' "$page" | head -1)

    if [[ -n "$fname" && -n "$fseg" ]]; then
        size=$(echo "$fseg" | grep -oE '[0-9]+\.?[0-9]*' | head -1)
        unit=$(echo "$fseg" | grep -oE '[KM]iB')
        echo "$id,$fname,$size,$unit" >> "$CSV"
    fi
    rm -f "$page"
    sleep 1
done

# running total
awk -F',' 'NR>1{s=$3; if($4=="KiB") s/=1024; t+=s; n++}
END{printf "%d maps, %.2f GiB total\n", n, t/1024}' "$CSV"
