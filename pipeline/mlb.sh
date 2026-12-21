#!/usr/bin/env bash
# Rebuild the MLB data from Retrosheet (via the Chadwick Bureau mirror on GitHub).
# Usage: pipeline/mlb.sh            -> rebuild only if a newer season than the site has is available
#        pipeline/mlb.sh --force    -> rebuild regardless
# Run from the repository root. Writes site/players.txt, site/bat.txt, site/pit.txt, site/pa.txt and the MLB team files.
set -euo pipefail
RAW=https://raw.githubusercontent.com/chadwickbureau/retrosheet/master/seasons
REG=https://raw.githubusercontent.com/chadwickbureau/register/master/data
mkdir -p work retro daily events reg bin

# 1. Which seasons exist?
latest=1999
for y in $(seq 2000 2100); do
  if curl -sfI "$RAW/$y/TEAM$y" >/dev/null; then latest=$y; else break; fi
done
echo "Latest Retrosheet season available: $latest"
have=$(cat pipeline/mlb_season.txt 2>/dev/null || echo 0)
if [[ "${1:-}" != "--force" && "$latest" -le "$have" ]]; then
  echo "Site already has MLB through $have; nothing to do."
  echo "updated=false" >> "${GITHUB_OUTPUT:-/dev/null}"
  exit 0
fi

# 2. Build the Chadwick cwdaily and cwevent tools from the bundled source.
for t in cwdaily cwevent; do
  if [[ ! -x bin/$t ]]; then
    (cd chadwick && gcc -O2 -w -DVERSION='"0.9"' -I. -Icwlib -o ../bin/$t cwtools/$t.c cwtools/cwtools.c cwlib/*.c)
  fi
done

# 3. Download event + roster files for every season.
: > retro/list.txt
for y in $(seq 2000 "$latest"); do
  mkdir -p "retro/$y"
  curl -sf "$RAW/$y/TEAM$y" -o "retro/$y/TEAM$y"
  awk -F, -v y="$y" -v B="$RAW" '$1!~/ALS|NLS/ {ext=($2=="A")?"EVA":"EVN"; print B"/"y"/"y$1"."ext" retro/"y"/"y$1"."ext; print B"/"y"/"$1 y".ROS retro/"y"/"$1 y".ROS"}' "retro/$y/TEAM$y" >> retro/list.txt
done
xargs -P 16 -n 2 sh -c '[ -s "$1" ] || curl -sf --retry 3 "$0" -o "$1" || echo "FAIL $0"' < retro/list.txt
for c in 0 1 2 3 4 5 6 7 8 9 a b c d e f; do curl -sf --retry 3 "$REG/people-$c.csv" -o "reg/people-$c.csv"; done

# 4. Play-by-play -> one row per player per game, and one row per plate appearance
#    (game, responsible batter, event type, batter event, at-bat, hit, sac bunt, sac fly, RBI).
for y in $(seq 2000 "$latest"); do
  (cd "retro/$y" && ../../bin/cwdaily -q -y "$y" -f 0-66 ${y}*.EV? > "../../daily/$y.csv" 2>/dev/null)
  (cd "retro/$y" && ../../bin/cwevent -q -y "$y" -f 0,12,34,35,36,37,38,39,43 ${y}*.EV? 2>/dev/null | awk -F, '$4=="\"T\""' | tr -d '"' > "../../events/$y.csv")
done

# 5. Database -> cherry-picked stats -> site files.
python pipeline/mlb_build_db.py
python pipeline/mlb_gen.py
python pipeline/mlb_render.py
python pipeline/mlb_export.py
python pipeline/team_gen.py mlb
python pipeline/mlb_pa.py
echo "$latest" > pipeline/mlb_season.txt
echo "updated=true" >> "${GITHUB_OUTPUT:-/dev/null}"
