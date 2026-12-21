"""Normalize NBA and NFL player game logs into the shared shape:
pid, date, season, opp, home, slotx, stats... ; plus a players table."""
import pandas as pd, numpy as np, glob, os
os.makedirs("work", exist_ok=True)

# ---------------- NBA ----------------
cols = ["game_id", "season", "season_type", "game_date", "athlete_id", "athlete_display_name", "team_id", "team_display_name",
        "opponent_team_id", "home_away", "starter", "did_not_play", "minutes", "points", "rebounds", "offensive_rebounds", "assists",
        "steals", "blocks", "turnovers", "fouls", "field_goals_made", "field_goals_attempted", "three_point_field_goals_made",
        "three_point_field_goals_attempted", "free_throws_made", "free_throws_attempted", "athlete_position_abbreviation"]
d = pd.concat([pd.read_parquet(f, columns=cols) for f in sorted(glob.glob("nba/pb_*.parquet"))], ignore_index=True)
d = d[(d.season_type == 2) & (d.did_not_play != True)]
d["team_id"] = d.team_id.astype(int); d["opponent_team_id"] = d.opponent_team_id.astype(int)
d = d[(d.team_id <= 30) & (d.opponent_team_id <= 30)]                      # drop All-Star games
cup = ["2023-12-09", "2024-12-17", "2025-12-16", "2026-12-11"]            # NBA Cup finals don't count
d = d[~d.game_date.astype(str).isin(cup)]
# Future Cup finals: the final is the only game on its date, in mid-December (seasons after 2026-27).
_gd = pd.to_datetime(d.game_date)
_per_day = d.drop_duplicates("game_id").groupby(d.game_date.astype(str)).size()
_solo = d.game_date.astype(str).map(_per_day) == 1
d = d[~(_solo & (d.season >= 2028) & (_gd.dt.month == 12) & _gd.dt.day.between(8, 21))]
d = d[d.minutes.fillna(0) > 0]
d["date"] = pd.to_datetime(d.game_date)
# latest name per franchise id
nm = d.sort_values("date").drop_duplicates("team_id", keep="last").set_index("team_id").team_display_name
abbr = {i: n.split()[-1] if not n.endswith("Blazers") else "Trail Blazers" for i, n in nm.items()}
abbr[3] = "Pelicans"; abbr[25] = "Thunder"; abbr[17] = "Nets"; abbr[30] = "Hornets"
N = pd.DataFrame({
    "pid": pd.to_numeric(d.athlete_id).astype("int64").astype(str), "date": d.date, "season": d.season.astype(int), "gid": d.game_id.astype(str),
    "opp": d.opponent_team_id.map(lambda x: f"T{x:02d}"), "team": d.team_id.map(lambda x: f"T{x:02d}"),
    "home": (d.home_away == "home").astype(int), "slotx": np.where(d.starter == True, 17, 18),
    "MIN": d.minutes.round().fillna(0), "PTS": d.points, "REB": d.rebounds, "OREB": d.offensive_rebounds, "AST": d.assists,
    "STL": d.steals, "BLK": d.blocks, "TOV": d.turnovers, "PF": d.fouls, "FGM": d.field_goals_made, "FGA": d.field_goals_attempted,
    "3PM": d.three_point_field_goals_made, "3PA": d.three_point_field_goals_attempted, "FTM": d.free_throws_made, "FTA": d.free_throws_attempted})
for c in N.columns[8:]: N[c] = N[c].fillna(0).astype("int32")
N = N.drop_duplicates(["pid", "gid"]).sort_values(["date", "gid"]).reset_index(drop=True)
first = N.groupby("pid").season.min()
pl = d.sort_values("date").drop_duplicates("athlete_id", keep="last")
NP = pd.DataFrame({"pid": pd.to_numeric(pl.athlete_id).astype("int64").astype(str).values, "name": pl.athlete_display_name.values,
                   "pos": pl.athlete_position_abbreviation.fillna("").values, "team": pl.team_id.map(abbr).values}).set_index("pid")
NP["new"] = first.reindex(NP.index) >= 2003       # first seen after the first covered season
NP["by"] = np.nan; NP["bm"] = np.nan; NP["bd"] = np.nan
N.to_parquet("work/nba_games.parquet"); NP.to_pickle("work/nba_players.pkl")
pd.to_pickle({f"T{k:02d}": v for k, v in abbr.items()}, "work/nba_teams.pkl")
full = nm.to_dict(); full[3] = "New Orleans Pelicans"; full[25] = "Oklahoma City Thunder"; full[17] = "Brooklyn Nets"; full[30] = "Charlotte Hornets"
pd.to_pickle({f"T{k:02d}": v for k, v in full.items()}, "work/nba_teams_full.pkl")
print("NBA", N.shape, N.date.min().date(), N.date.max().date())
for n, s in [("LeBron James", 2018), ("Stephen Curry", 2016), ("Kobe Bryant", 2006), ("Russell Westbrook", 2017)]:
    pid = NP.index[NP.name == n][0]; x = N[(N.pid == pid) & (N.season == s)]
    print(" ", n, s, "G", len(x), "PTS", x.PTS.sum(), "REB", x.REB.sum(), "AST", x.AST.sum(), "3PM", x["3PM"].sum())

# ---------------- NFL ----------------
f = pd.concat([pd.read_csv(p, low_memory=False) for p in sorted(glob.glob("nfl/sp_*.csv.gz"))], ignore_index=True)
f = f[f.season_type == "REG"]
games = pd.read_csv("nfl/games.csv")
gm = games.set_index("game_id")
f = f[f.game_id.isin(gm.index)]
f["date"] = pd.to_datetime(f.game_id.map(gm.gameday))
f["home"] = (f.team == f.game_id.map(gm.home_team)).astype(int)
fr = {"OAK": "LV", "SD": "LAC", "STL": "LA", "LAR": "LA"}
f["team"] = f.team.replace(fr); f["opponent_team"] = f.opponent_team.replace(fr)
z = lambda c: f[c].fillna(0)
F = pd.DataFrame({
    "pid": f.player_id.astype(str), "date": f.date, "season": f.season.astype(int), "gid": f.game_id, "opp": f.opponent_team,
    "team": f.team, "home": f.home, "slotx": 16,
    "PYD": z("passing_yards"), "RYD": z("rushing_yards"), "REYD": z("receiving_yards"),
    "CMP": z("completions"), "ATT": z("attempts"), "PTD": z("passing_tds"), "INT": z("passing_interceptions"), "SK": z("sacks_suffered"),
    "CAR": z("carries"), "RTD": z("rushing_tds"), "REC": z("receptions"), "TGT": z("targets"), "RETD": z("receiving_tds"),
    "TKL": z("def_tackles_solo") + z("def_tackle_assists"), "DSK2": (z("def_sacks") * 2).round(),
    "DINT": z("def_interceptions"), "PD": z("def_pass_defended"), "FF": z("def_fumbles_forced"),
    "FUM": z("rushing_fumbles_lost") + z("receiving_fumbles_lost") + z("sack_fumbles_lost")})
for c in F.columns[8:]: F[c] = F[c].astype("int32")
F = F.drop_duplicates(["pid", "gid"]).sort_values(["date", "gid"]).reset_index(drop=True)
p = pd.read_csv("nfl/players.csv.gz", low_memory=False).drop_duplicates("gsis_id").set_index("gsis_id")
pl = f.sort_values("date").drop_duplicates("player_id", keep="last").set_index("player_id")
FP = pd.DataFrame(index=pl.index.astype(str))
FP["name"] = pl.player_display_name; FP["pos"] = pl.position.fillna(""); FP["team"] = pl.team
bd = pd.to_datetime(p.birth_date.reindex(FP.index), errors="coerce")
FP["by"] = bd.dt.year; FP["bm"] = bd.dt.month; FP["bd"] = bd.dt.day
rk = p.rookie_season.reindex(FP.index); first = F.groupby("pid").season.min().reindex(FP.index)
FP["new"] = np.where(rk.notna(), rk >= 1999, first >= 2000)
F.to_parquet("work/nfl_games.parquet"); FP.to_pickle("work/nfl_players.pkl")
print("NFL", F.shape, F.date.min().date(), F.date.max().date(), "birthdates", FP.by.notna().mean().round(3))
for n, s in [("Patrick Mahomes", 2018), ("Peyton Manning", 2013), ("Christian McCaffrey", 2019), ("T.J. Watt", 2021), ("Calvin Johnson", 2012)]:
    pid = FP.index[FP.name == n][0]; x = F[(F.pid == pid) & (F.season == s)]
    print(" ", n, s, "G", len(x), "PYD", x.PYD.sum(), "PTD", x.PTD.sum(), "RYD", x.RYD.sum(), "REC", x.REC.sum(), "REYD", x.REYD.sum(), "SK", x.DSK2.sum() / 2)
