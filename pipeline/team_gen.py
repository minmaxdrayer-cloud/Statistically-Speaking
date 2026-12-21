"""Team (franchise) distinctions for one league: python pipeline/team_gen.py mlb|nba|nfl
Builds team game logs from the player game logs, finds splits where one franchise stands alone,
and writes site/<lg>_teams.txt (game rows) and site/<lg>_teams_meta.txt (teams + distinctions).
Must run after the league's player export, because team ids follow on from the player list."""
import pandas as pd, numpy as np, json, gzip, base64, sys, os, hashlib, glob

LG = sys.argv[1]
ROLE = {"mlb": "TM", "nba": "TN", "nfl": "TF"}[LG]
SINCE = {"mlb": "since 2000", "nba": "since 2001-02", "nfl": "since 1999"}[LG]
PFILE = {"mlb": "site/players.txt", "nba": "site/nba_players.txt", "nfl": "site/nfl_players.txt"}[LG]
def b64json(path): return json.loads(gzip.decompress(base64.b64decode(open(path).read())))
pmeta = b64json(PFILE)
OFFSET = len(pmeta["players"])
TEAMCODES = [t[0] for t in pmeta["teams"]]
tidx = {t: i for i, t in enumerate(TEAMCODES)}

# ---------------- team game logs ----------------
if LG == "mlb":
    g = pd.read_parquet("work/games.parquet")
    m = {"R": "B_R", "H": "B_H", "D2": "B_2B", "D3": "B_3B", "HR": "B_HR", "BB": "B_BB", "SO": "B_SO", "SB": "B_SB",
         "PSO": "P_SO", "HA": "P_H", "ER": "P_ER", "OUT": "P_OUT"}
    for k, v in m.items(): g[k] = g[v].astype("int32")
    T = g.groupby(["gid", "team"]).agg(date=("date", "first"), opp=("opp", "first"), home=("home", "first"), **{k: (k, "sum") for k in m}).reset_index()
    T["season"] = T.date.dt.year
    o = T[["gid", "team", "R"]].rename(columns={"team": "opp", "R": "RA"})
    T = T.merge(o, on=["gid", "opp"], how="left")
    _LY = max(int(p.split("/")[-1][4:]) for p in glob.glob("retro/*/TEAM*"))
    NAMES = {}
    for line in open(f"retro/{_LY}/TEAM{_LY}"):
        c, lg, city, nick = line.strip().split(",")[:4]; NAMES[c] = (f"{city} {nick}", nick)
    NAMES.update({"ANA": ("Los Angeles Angels", "Angels"), "ATH": ("Athletics", "Athletics"), "WAS": ("Washington Nationals", "Nationals"), "MIA": ("Miami Marlins", "Marlins")})
    S = ["R", "RA", "W", "L", "H", "D2", "D3", "HR", "BB", "SO", "SB", "PSO", "HA", "ER", "OUT"]; I16 = []
    MONTHFOLD = lambda mth: mth.clip(lower=4)
elif LG == "nba":
    g = pd.read_parquet("work/nba_games.parquet")
    SS = ["PTS", "REB", "OREB", "AST", "STL", "BLK", "TOV", "FGM", "FGA", "3PM", "3PA", "FTM", "FTA"]
    T = g.groupby(["gid", "team"]).agg(date=("date", "first"), season=("season", "first"), opp=("opp", "first"), home=("home", "first"), **{k: (k, "sum") for k in SS}).reset_index()
    o = T[["gid", "team", "PTS"]].rename(columns={"team": "opp", "PTS": "PA"})
    T = T.merge(o, on=["gid", "opp"], how="left")
    full = pd.read_pickle("work/nba_teams_full.pkl"); nick = pd.read_pickle("work/nba_teams.pkl")
    NAMES = {c: (full.get(c, nick.get(c, c)), nick.get(c, c)) for c in TEAMCODES}
    S = ["PTS", "PA", "W", "L"] + [c for c in SS if c != "PTS"]; I16 = []
    MONTHFOLD = lambda mth: mth
else:
    g = pd.read_parquet("work/nfl_games.parquet"); g = g[g.opp.notna()]
    SS = ["PYD", "RYD", "PTD", "RTD", "INT", "SK", "DSK2", "DINT", "FUM"]
    T = g.groupby(["gid", "team"]).agg(date=("date", "first"), season=("season", "first"), opp=("opp", "first"), home=("home", "first"), **{k: (k, "sum") for k in SS}).reset_index()
    games = pd.read_csv("nfl/games.csv").set_index("game_id")
    hs, as_ = T.gid.map(games.home_score), T.gid.map(games.away_score)
    T["PF"] = np.where(T.home == 1, hs, as_); T["PA"] = np.where(T.home == 1, as_, hs)
    T = T[T.PF.notna() & T.PA.notna()]
    FULLN = {"ARI": "Arizona Cardinals", "ATL": "Atlanta Falcons", "BAL": "Baltimore Ravens", "BUF": "Buffalo Bills", "CAR": "Carolina Panthers",
             "CHI": "Chicago Bears", "CIN": "Cincinnati Bengals", "CLE": "Cleveland Browns", "DAL": "Dallas Cowboys", "DEN": "Denver Broncos",
             "DET": "Detroit Lions", "GB": "Green Bay Packers", "HOU": "Houston Texans", "IND": "Indianapolis Colts", "JAX": "Jacksonville Jaguars",
             "KC": "Kansas City Chiefs", "LA": "Los Angeles Rams", "LAC": "Los Angeles Chargers", "LV": "Las Vegas Raiders", "MIA": "Miami Dolphins",
             "MIN": "Minnesota Vikings", "NE": "New England Patriots", "NO": "New Orleans Saints", "NYG": "New York Giants", "NYJ": "New York Jets",
             "PHI": "Philadelphia Eagles", "PIT": "Pittsburgh Steelers", "SEA": "Seattle Seahawks", "SF": "San Francisco 49ers",
             "TB": "Tampa Bay Buccaneers", "TEN": "Tennessee Titans", "WAS": "Washington Commanders"}
    NAMES = {c: (FULLN.get(c, c), FULLN.get(c, c).split()[-1]) for c in TEAMCODES}
    S = ["PYD", "RYD", "PF", "PA", "W", "L"] + [c for c in SS if c not in ("PYD", "RYD")]; I16 = ["PYD", "RYD"]
    MONTHFOLD = lambda mth: mth.where(mth != 2, 1)

FOR, AGAINST = {"mlb": ("R", "RA"), "nba": ("PTS", "PA"), "nfl": ("PF", "PA")}[LG]
T = T[T[AGAINST].notna()].copy()
T["W"] = (T[FOR] > T[AGAINST]).astype(int); T["L"] = (T[FOR] < T[AGAINST]).astype(int)
for c in S: T[c] = T[c].astype("int32")
T = T[T.team.isin(tidx) & T.opp.isin(tidx)].rename(columns={"team": "pid"})
T["month"] = MONTHFOLD(T.date.dt.month); T["dow"] = T.date.dt.dayofweek
T = T.sort_values(["date", "gid"]).reset_index(drop=True)
print(LG, "team games", len(T))

# ---------------- families ----------------
specs = {}
base = {"role": ROLE}
def agg(by, fk0, window):
    keys = by + ["pid"] + (["season"] if window == "season" else [])
    r = T.groupby(keys)[S].sum().reset_index()
    r["fk"] = fk0 + ("|" + r[by].astype(str).agg("|".join, axis=1) if by else "")
    for fk in r.fk.unique():
        parts = fk.split("|"); sp = dict(base, window=window)
        for i, col in enumerate(by): sp[col] = parts[1 + i]
        specs[fk] = sp
    return r
def sfirst(Ns):
    c = T.groupby(["pid", "season"])[S].cumsum(); c["n"] = T.groupby(["pid", "season"]).cumcount() + 1
    c["pid"] = T.pid.values; c["season"] = T.season.values; c["date"] = T.date.values
    out = []
    for N in Ns:
        r = c[c.n == N].copy(); r["fk"] = f"Xsfirst|{N}"; specs[f"Xsfirst|{N}"] = dict(base, window="first", N=N, perseason=1); out.append(r)
    return pd.concat(out)
fams = [agg([], "Xseason", "season")]
for b in ["month", "opp", "home", "dow"]: fams.append(agg([b], f"Xs{b}", "season"))
for b in ["opp", "month", "dow"]: fams.append(agg([b], f"Xc{b}", "career"))
fams.append(sfirst([2, 3, 4, 5, 6, 8] if LG == "nfl" else [5, 10, 20, 30]))
r = T[["pid", "date", "season", "opp"] + S].copy(); r["fk"] = "Xgame"; specs["Xgame"] = dict(base, window="game"); fams.append(r)
r = T[["pid", "date", "season", "opp"] + S].copy(); r["fk"] = "Xgamevs|" + r.opp
for o in r.opp.unique(): specs[f"Xgamevs|{o}"] = dict(base, window="game", opp=o)
fams.append(r)
R = pd.concat(fams, ignore_index=True)
R["isgame"] = R.fk.str.startswith("Xgame")
if LG == "nfl":   # Tuesday/Wednesday/Friday NFL games are too rare to make families
    R = R[~R.fk.str.match(r"^X[cs]dow\|[124]$")]
print(LG, "team rows", len(R))

if LG == "mlb":
    PAIRS = [("R", "HR"), ("HR", "SB"), ("H", "HR"), ("R", "SB"), ("W", "HR"), ("W", "PSO"), ("D2", "HR"), ("HR", "PSO")]
    SINGLE = ["R", "HR", "SB", "W", "PSO", "H", "D2"]; BAD = ["RA", "L", "SO", "ER"]
elif LG == "nba":
    PAIRS = [("PTS", "AST"), ("PTS", "3PM"), ("REB", "BLK"), ("STL", "BLK"), ("AST", "3PM"), ("W", "3PM"), ("W", "PTS"), ("PTS", "REB")]
    SINGLE = ["PTS", "3PM", "AST", "REB", "BLK", "STL", "W"]; BAD = ["PA", "TOV", "L"]
else:
    PAIRS = [("PYD", "PTD"), ("RYD", "RTD"), ("DSK2", "DINT"), ("PF", "RYD"), ("W", "RTD"), ("W", "DSK2"), ("PTD", "RTD"), ("W", "DINT")]
    SINGLE = ["PF", "PYD", "RYD", "PTD", "RTD", "DSK2", "DINT", "W"]; BAD = ["PA", "INT", "FUM", "L", "SK"]

fsz = R.groupby("fk").size(); big = R.fk.map(fsz) >= 25
def frontier(a, b):
    d = R.loc[big & ~(R.isgame & ((a in ("W", "L")) | (b in ("W", "L")))), ["fk", a, b]].copy()
    d = d.sort_values(["fk", a, b], ascending=[True, False, False])
    prev = d.groupby("fk")[b].cummax().groupby(d.fk).shift(1)
    same = lambda k: (d.fk == d.fk.shift(k)) & (d[a] == d[a].shift(k)) & (d[b] == d[b].shift(k))
    return d[(prev.isna() | (d[b] > prev)) & ~same(1) & ~same(-1)]
def umax(s):
    d = R.loc[big & ~(R.isgame & (s in ("W", "L"))), ["fk", s]]
    mx = d.groupby("fk")[s].transform("max"); top = d[(d[s] == mx) & (d[s] > 0)]
    top = top[top.fk.map(top.groupby("fk").size()) == 1]
    second = d[d[s] < d.fk.map(d.groupby("fk")[s].max())].groupby("fk")[s].max()
    return top, top.fk.map(second).fillna(0)
pc = sorted(set(x for p in PAIRS for x in p))
q90 = R.loc[big, ["fk"] + pc].copy()
for c in pc: q90[c] = q90[c].where(q90[c] > 0)
q90 = q90.groupby("fk")[pc].quantile(0.9).fillna(0)
W = []
for a, b in PAIRS:
    fr = frontier(a, b)
    ok = (fr[a].values >= np.maximum(q90.loc[fr.fk, a].values, 2)) & (fr[b].values >= np.maximum(q90.loc[fr.fk, b].values, 2))
    f = fr[ok]; W.append(pd.DataFrame({"i": f.index, "kind": "pair", "a": a, "b": b, "ru": 0}))
for s in SINGLE:
    t, ru = umax(s); W.append(pd.DataFrame({"i": t.index, "kind": "single", "a": s, "b": "", "ru": ru.values}))
for s in BAD:
    t, ru = umax(s); W.append(pd.DataFrame({"i": t.index, "kind": "badsingle", "a": s, "b": "", "ru": ru.values}))
W = pd.concat(W, ignore_index=True).join(R.drop(columns=["month", "dow", "home", "isgame"], errors="ignore"), on="i")
W["fsize"] = W.fk.map(fsz).values
print(LG, "team wins", len(W))

# ---------------- sentences ----------------
MON = {1: "January", 2: "February", 3: "March", 4: "April", 5: "May", 6: "June", 7: "July", 8: "August", 9: "September", 10: "October", 11: "November", 12: "December"}
if LG == "mlb": MON[4] = "March/April"
DOW = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
SN = {"mlb": {"R": "runs", "RA": "runs allowed", "W": "wins", "L": "losses", "H": "hits", "D2": "doubles", "D3": "triples", "HR": "home runs", "BB": "walks",
              "SO": "strikeouts at the plate", "SB": "stolen bases", "PSO": "pitching strikeouts", "HA": "hits allowed", "ER": "earned runs allowed"},
      "nba": {"PTS": "points", "PA": "points allowed", "W": "wins", "L": "losses", "REB": "rebounds", "OREB": "offensive rebounds", "AST": "assists",
              "STL": "steals", "BLK": "blocks", "TOV": "turnovers", "3PM": "threes"},
      "nfl": {"PF": "points", "PA": "points allowed", "W": "wins", "L": "losses", "PYD": "passing yards", "RYD": "rushing yards", "PTD": "passing TDs",
              "RTD": "rushing TDs", "INT": "interceptions thrown", "SK": "sacks allowed", "DSK2": "sacks", "DINT": "interceptions", "FUM": "fumbles lost"}}[LG]
nickof = lambda c: NAMES.get(c, (c, c))[1]
def val(s, v): return f"{v / 2:g}" if s == "DSK2" else f"{int(v):,}"
def window(fk):
    t = fk.split("|"); f = t[0][1:]
    if f == "season": return "in a single season", 1.0
    if f == "smonth": return f"in {MON[int(t[1])]} of a single season", 1.0
    if f == "sopp": return f"vs. the {nickof(t[1])} in a single season", 1.1
    if f == "shome": return f"in {'home' if t[1] == '1' else 'road'} games in a single season", 0.7
    if f == "sdow": return f"in {DOW[int(t[1])]} games in a single season", 0.9
    if f == "copp": return f"in games against the {nickof(t[1])}", 0.9
    if f == "cmonth": return f"in {MON[int(t[1])]} games", 0.6
    if f == "cdow": return f"in {DOW[int(t[1])]} games", 0.75
    if f == "sfirst": return f"in the first {t[1]} games of a season", 1.2
    if f == "game": return "in a single game", 1.0
    if f == "gamevs": return f"in a single game vs. the {nickof(t[1])}", 1.3
    raise ValueError(fk)
def label(s): return f"{s - 1}-{str(s)[2:]}" if LG == "nba" else str(s)
def ctx(fk, r):
    f = fk.split("|")[0][1:]
    if f.startswith("s"): return label(int(r["season"]))
    if f in ("game", "gamevs"):
        d = pd.Timestamp(r["date"]).strftime("%b %-d, %Y"); return d + ("" if f == "gamevs" else f" vs. {nickof(r['opp'])}")
    return ""
out = []
for r in W.to_dict("records"):
    fk = r["fk"]; w, wt = window(fk)
    if r["kind"] != "pair":
        s = r["a"]; txt = f"Most {SN[s]} {w} {SINCE}: {val(s, r[s])}"; sub = f"next best: {val(s, r['ru'])}" if r["ru"] > 0 else ""
        conds = [[s, ">=", float(r[s])]]
    else:
        a, b = r["a"], r["b"]; txt = f"Only team {SINCE} with {val(a, r[a])}+ {SN[a]} and {val(b, r[b])}+ {SN[b]} {w}"; sub = ""
        conds = [[a, ">=", float(r[a])], [b, ">=", float(r[b])]]
    x = ctx(fk, r); sub = " · ".join(v for v in [x, sub] if v)
    score = wt * (1 + 0.3 * np.log10(r["fsize"])) + (0.45 if r["kind"] == "pair" else 0)
    score += 0.35 * int(hashlib.md5((r["pid"] + fk + r["a"] + r["b"]).encode()).hexdigest()[:6], 16) / 0xffffff
    ft = fk.split("|")[0]
    grp = ft + "|" + ("" if ft == "Xsfirst" else fk.split("|")[-1]) + "|" + r["kind"] + r["a"] + r["b"]
    out.append(dict(pid=r["pid"], fk=fk, txt=txt, sub=sub, bad=int(r["kind"] == "badsingle"), score=score, conds=conds, grp=grp, ftype=ft))
X = pd.DataFrame(out)
X = X[~X.conds.map(lambda c: len(c) > 1 and any(v[2] < 2 for v in c))]
X = X.sort_values("score", ascending=False).drop_duplicates(["pid", "grp"])
X["pair"] = X.conds.map(lambda c: "/".join(v[0] for v in c))
X["rk_f"] = X.groupby(["pid", "bad", "ftype"]).cumcount(); X["rk_p"] = X.groupby(["pid", "bad", "pair"]).cumcount()
X = X[(X.rk_f < 4) & (X.rk_p < 5)]
X["rk"] = X.groupby(["pid", "bad"]).cumcount()
X = X[((X.bad == 0) & (X.rk < 30)) | ((X.bad == 1) & (X.rk < 10))]
print(LG, "team distinctions kept", len(X), "for", X.pid.nunique(), "teams")

# ---------------- export ----------------
teams = sorted(T.pid.unique()); tpos = {t: i for i, t in enumerate(teams)}
day0 = pd.Timestamp("2000-01-01")
U8 = [c for c in S if c not in I16]
T["slotx"] = 16
buf = np.array([len(T)], dtype="<u4").tobytes()
buf += (T.pid.map(tpos) + OFFSET).astype("<u2").values.tobytes()
buf += ((T.date - day0).dt.days + 400).astype("<u2").values.tobytes()
for c in I16: buf += T[c].astype("<i2").values.tobytes()
buf += T.opp.map(tidx).astype("u1").values.tobytes()
for c in ["home", "slotx"] + U8: buf += T[c].clip(0, 255).astype("u1").values.tobytes()
open(f"site/{LG}_teams.txt", "w").write(base64.b64encode(gzip.compress(buf, 9)).decode())
stats = {}
for r in X.itertuples():
    sp = dict(specs[r.fk]); sp["conds"] = r.conds
    stats.setdefault(r.pid, []).append([r.txt, r.sub, int(r.bad), sp])
tot = T.groupby("pid").agg(n=("season", "size"), y0=("season", "min"), y1=("season", "max"))
tm = [{"id": "team-" + c, "n": NAMES.get(c, (c, c))[0], "nick": nickof(c), "code": c, "team": 1, "b": None, "d": 0,
       "g": int(tot.loc[c].n), "y": [int(tot.loc[c].y0), int(tot.loc[c].y1)], "t": "", "pos": "Team", "s": stats.get(c, [])} for c in teams]
js = json.dumps({"offset": OFFSET, "role": ROLE, "cols": {"i16": I16, "u8": ["opp", "home", "slotx"] + U8}, "teams": tm}, separators=(",", ":"), allow_nan=False)
open(f"site/{LG}_teams_meta.txt", "w").write(base64.b64encode(gzip.compress(js.encode(), 9)).decode())
print(LG, "team files", os.path.getsize(f"site/{LG}_teams.txt") // 1000, "KB data,", os.path.getsize(f"site/{LG}_teams_meta.txt") // 1000, "KB meta")
for nm in sys.argv[2:]:
    c = next(k for k, v in NAMES.items() if v[0] == nm)
    print("\n=====", nm)
    for r in X[X.pid == c].itertuples(): print(("  [BAD] " if r.bad else "  ") + r.txt + (f"  ({r.sub})" if r.sub else ""))
