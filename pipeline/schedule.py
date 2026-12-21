"""Upcoming NBA and NFL games (next 10 days) for Tonight's Notes -> site/schedule.json"""
import pandas as pd, json, glob
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
now = datetime.now(timezone.utc)
lo, hi = now - timedelta(hours=18), now + timedelta(days=10)
out = {"generated": now.strftime("%Y-%m-%dT%H:%MZ"), "nba": [], "nfl": []}
iso = lambda t: t.strftime("%Y-%m-%dT%H:%MZ")

files = sorted(glob.glob("nba/sched_*.parquet"))
if files:
    s = pd.read_parquet(files[-1], columns=["start_date", "season_type", "home_id", "away_id"])
    s = s[s.season_type == 2]
    s["t"] = pd.to_datetime(s.start_date, utc=True)
    s = s[(s.t >= lo) & (s.t <= hi)]
    for r in s.sort_values("t").itertuples():
        h, a = int(r.home_id), int(r.away_id)
        if h <= 30 and a <= 30: out["nba"].append({"t": iso(r.t), "h": f"T{h:02d}", "a": f"T{a:02d}"})

g = pd.read_csv("nfl/games.csv")
g = g[(g.game_type == "REG") & g.home_score.isna() & g.gameday.notna()]
fr = {"OAK": "LV", "SD": "LAC", "STL": "LA", "LAR": "LA"}
for r in g.itertuples():
    try:
        local = datetime.strptime(f"{r.gameday} {r.gametime if isinstance(r.gametime, str) else '13:00'}", "%Y-%m-%d %H:%M").replace(tzinfo=ZoneInfo("America/New_York"))
    except ValueError:
        continue
    t = local.astimezone(timezone.utc)
    if lo <= t <= hi: out["nfl"].append({"t": iso(t), "h": fr.get(r.home_team, r.home_team), "a": fr.get(r.away_team, r.away_team), "w": int(r.week)})
out["nfl"].sort(key=lambda x: x["t"])
json.dump(out, open("site/schedule.json", "w"), separators=(",", ":"))
print("schedule:", len(out["nba"]), "NBA games,", len(out["nfl"]), "NFL games in the next 10 days")
