#!/usr/bin/env bash
# Rebuild the NBA and NFL data (run nightly). Run from the repository root.
# NBA: ESPN box scores from the sportsdataverse data releases. NFL: nflverse.
# Writes the NBA and NFL player and team files in site/, plus site/schedule.json for Tonight's Notes.
set -euo pipefail
mkdir -p work nba nfl
NBA=https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_nba_player_boxscores
NFL=https://github.com/nflverse/nflverse-data/releases/download
get() { curl -sfL --retry 3 "$1" -o "$2.tmp" && mv "$2.tmp" "$2"; }

yr=$(date -u +%Y); mo=$(date -u +%-m)
# NBA seasons are named by the year they end; the newest file may not exist yet in early autumn.
nba_last=$(( mo >= 9 ? yr + 1 : yr ))
for y in $(seq 2002 "$nba_last"); do
  # past seasons only need downloading once; the last two are refreshed every run
  if [[ ! -s "nba/pb_$y.parquet" || $y -ge $(( nba_last - 1 )) ]]; then get "$NBA/player_box_$y.parquet" "nba/pb_$y.parquet" || echo "NBA $y not available"; fi
done
# NFL seasons are named by the year they start.
nfl_last=$(( mo >= 8 ? yr : yr - 1 ))
for y in $(seq 1999 "$nfl_last"); do
  if [[ ! -s "nfl/sp_$y.csv.gz" || $y -ge $(( nfl_last - 1 )) ]]; then get "$NFL/stats_player/stats_player_week_$y.csv.gz" "nfl/sp_$y.csv.gz" || echo "NFL $y not available"; fi
done
get "https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_nba_schedules/nba_schedule_$nba_last.parquet" "nba/sched_$nba_last.parquet" || echo "NBA schedule $nba_last not available"
get "$NFL/players/players.csv.gz" nfl/players.csv.gz
get https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv nfl/games.csv

python pipeline/nbanfl_prep.py
python pipeline/nbanfl_gen.py nba
python pipeline/nbanfl_gen.py nfl
python pipeline/team_gen.py nba
python pipeline/team_gen.py nfl
python pipeline/schedule.py
