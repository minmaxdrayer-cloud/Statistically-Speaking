"""Cherry-picked stat generator for NBA ('N') and NFL ('F'), same method as the MLB one:
aggregate many families, keep strict Pareto-frontier rows for stat pairs and unique maxima."""
import pandas as pd, numpy as np, json, gzip, os, sys, hashlib, time

LG = sys.argv[1]   # nba | nfl
t0 = time.time()
g = pd.read_parquet(f"work/{LG}_games.parquet"); g = g[g.opp.notna()].reset_index(drop=True)
P = pd.read_pickle(f"work/{LG}_players.pkl")
role = "N" if LG == "nba" else "F"
g["month"] = g.date.dt.month
g["dow"] = g.date.dt.dayofweek
if LG == "nfl": g.loc[g.month == 2, "month"] = 1
g["new"] = g.pid.map(P.new).fillna(False).astype(bool)
by, bm, bd = g.pid.map(P.by), g.pid.map(P.bm), g.pid.map(P.bd)
g["age"] = g.date.dt.year - by - ((g.date.dt.month < bm) | ((g.date.dt.month == bm) & (g.date.dt.day < bd)))
REF = (9, 1)   # NFL season age = age on Sep 1
g["sage"] = g.season - by - ((bm > REF[0]) | ((bm == REF[0]) & (bd > REF[1])))
g["seq"] = 1; g["slot"] = g.slotx & 15

if LG == "nba":
    S = ["MIN", "PTS", "REB", "OREB", "AST", "STL", "BLK", "TOV", "PF", "FGM", "FGA", "3PM", "3PA", "FTM", "FTA"]
    FIRST = [5, 10, 15, 20, 25, 30, 41, 50, 82, 100]; FIRSTVS = [3, 4, 5, 6, 8, 10, 12, 15, 20]; SFIRST = [3, 5, 7, 10, 15, 20, 25, 30, 41]
    CAREER_BY = ["opp", "month", "dow", "slot"]; SEASON_BY = ["month", "opp", "home", "dow", "slot"]; BAGE = []; SAGE = []; SAGEO = []
else:
    S = ["PYD", "RYD", "REYD", "CMP", "ATT", "PTD", "INT", "SK", "CAR", "RTD", "REC", "TGT", "RETD", "TKL", "DSK2", "DINT", "PD", "FF", "FUM"]
    FIRST = [2, 3, 4, 5, 8, 10, 16, 17, 20, 25, 32, 50]; FIRSTVS = [2, 3, 4, 5, 6, 8, 10]; SFIRST = [2, 3, 4, 5, 6, 8, 10]
    CAREER_BY = ["opp", "month", "dow"]; SEASON_BY = ["month", "opp", "home", "dow"]; BAGE = [23, 24, 25]; SAGE = [21, 22, 23, 24]; SAGEO = [34, 36, 38, 40]
for c in S: g[c] = g[c].astype("int32")

specs = {}
def reg_spec(fk, **s): specs[fk] = s
base = {"role": role}

def first_n(d, by, Ns, fkfmt, new_only=True, keyed=True):
    if new_only: d = d[d.new]
    gb = by + ["pid"]
    c = d.groupby(gb)[S].cumsum(); c["n"] = d.groupby(gb).cumcount() + 1
    for col in gb: c[col] = d[col].values
    c["date"] = d.date.values; c["season"] = d.season.values; c["opp"] = d.opp.values
    out = []
    kb = by if keyed else []
    for N in Ns:
        r = c[c.n == N].copy()
        r["fk"] = fkfmt + "|" + str(N) + ("|" + r[kb].astype(str).agg("|".join, axis=1) if kb else "")
        for fk in r.fk.unique():
            parts = fk.split("|"); sp = dict(base, window="first", N=N)
            for i, col in enumerate(kb): sp[col] = parts[2 + i]
            if not keyed: sp["perseason"] = 1
            reg_spec(fk, **sp)
        out.append(r)
    return pd.concat(out)

def agg(d, by, fkfmt, window, extra=None, new_only=False, spec_extra=None):
    if extra is not None: d = d[extra]
    if new_only: d = d[d.new]
    keys = by + ["pid"] + (["season"] if window == "season" else [])
    r = d.groupby(keys)[S].sum().reset_index()
    r["fk"] = fkfmt + ("|" + r[by].astype(str).agg("|".join, axis=1) if by else "")
    for fk in r.fk.unique():
        parts = fk.split("|"); sp = dict(base, window=window, **(spec_extra or {}))
        for i, col in enumerate(by): sp[col] = parts[1 + i]
        reg_spec(fk, **sp)
    return r

fams = [first_n(g, [], FIRST, f"{role}first"), first_n(g, ["opp"], FIRSTVS, f"{role}firstvs"),
        first_n(g, ["season"], SFIRST, f"{role}sfirst", new_only=False, keyed=False)]
for b in CAREER_BY: fams.append(agg(g, [b], f"{role}c{b}", "career"))
for A in BAGE: fams.append(agg(g, [], f"{role}bage{A}", "career", extra=g.age < A, new_only=True, spec_extra={"agelt": A}))
for b in SEASON_BY: fams.append(agg(g, [b], f"{role}s{b}", "season"))
for A in SAGE: fams.append(agg(g, [], f"{role}sage{A}", "season", extra=g.sage <= A, spec_extra={"sagele": A}))
for A in SAGEO: fams.append(agg(g, [], f"{role}sageo{A}", "season", extra=g.sage >= A, spec_extra={"sagege": A}))
r = g[["pid", "date", "season", "opp"] + S].copy(); r["fk"] = f"{role}game"; reg_spec(f"{role}game", **dict(base, window="game")); fams.append(r)
r = g[["pid", "date", "season", "opp"] + S].copy(); r["fk"] = f"{role}gamevs|" + r.opp
for o in r.opp.unique(): reg_spec(f"{role}gamevs|{o}", **dict(base, window="game", opp=o))
fams.append(r)
R = pd.concat(fams, ignore_index=True)
print(LG, "rows", len(R), round(time.time() - t0))

# derived stats (must match engine.js)
if LG == "nba":
    R["MISS"] = R.FGA - R.FGM
    R["FGP"] = np.where(R.FGA > 0, R.FGM / R.FGA.clip(lower=1), 0)
    R["3PP"] = np.where(R["3PA"] > 0, R["3PM"] / R["3PA"].clip(lower=1), 0)
    PAIRS = [("PTS", "REB"), ("PTS", "AST"), ("REB", "AST"), ("PTS", "3PM"), ("PTS", "STL"), ("PTS", "BLK"), ("REB", "BLK"),
             ("AST", "STL"), ("3PM", "AST"), ("PTS", "FTM"), ("REB", "STL"), ("AST", "BLK"), ("STL", "BLK"), ("3PM", "REB")]
    SINGLE = ["PTS", "REB", "AST", "STL", "BLK", "3PM", "FTM", "OREB"]
    SPECIAL = [("PTS", "TOV", -1, (R.TOV <= R.PTS / 10) & (R.PTS >= 20), "good"),
               ("PTS", "FGA", -1, (R.FGA <= R.PTS * 0.5) & (R.PTS >= 20), "good"),
               ("AST", "TOV", -1, (R.TOV <= R.AST / 5) & (R.AST >= 10), "good"),
               ("FGA", "FGP", 1, (R.FGP >= .600) & (R.FGA >= 10), "good"),
               ("3PA", "3PP", 1, (R["3PP"] >= .450) & (R["3PA"] >= 8), "good"),
               ("FGA", "FGP", -1, (R.FGP <= .300) & (R.FGA >= 15), "bad"),
               ("3PA", "3PM", -1, (R["3PM"] <= R["3PA"] * .1) & (R["3PA"] >= 8), "bad")]
    BAD = ["TOV", "MISS", "PF"]
else:
    R["SCRY"] = R.RYD + R.REYD; R["TD"] = R.RTD + R.RETD
    R["CMPP"] = np.where(R.ATT > 0, R.CMP / R.ATT.clip(lower=1), 0)
    R["YPC"] = np.where(R.CAR > 0, R.RYD / R.CAR.clip(lower=1), 0)
    PAIRS = [("PYD", "PTD"), ("PYD", "RYD"), ("PTD", "RTD"), ("RYD", "RTD"), ("REC", "REYD"), ("REYD", "RETD"), ("RYD", "REYD"),
             ("SCRY", "TD"), ("CAR", "RYD"), ("TKL", "DSK2"), ("DSK2", "FF"), ("DINT", "PD"), ("REC", "RETD"), ("CMP", "PTD")]
    SINGLE = ["PYD", "PTD", "RYD", "RTD", "REC", "REYD", "RETD", "DSK2", "DINT", "TKL", "SCRY", "TD", "FF"]
    SPECIAL = [("PTD", "INT", -1, (R.INT <= R.PTD / 4) & (R.PTD >= 3), "good"),
               ("PYD", "INT", -1, (R.INT * 300 <= R.PYD) & (R.PYD >= 250), "good"),
               ("ATT", "CMPP", 1, (R.CMPP >= .72) & (R.ATT >= 20), "good"),
               ("CAR", "YPC", 1, (R.YPC >= 6) & (R.CAR >= 10), "good"),
               ("REC", "FUM", -1, (R.FUM == 0) & (R.REC >= 10), "good"),
               ("ATT", "PTD", -1, (R.PTD <= R.ATT / 100) & (R.ATT >= 40), "bad"),
               ("ATT", "CMPP", -1, (R.CMPP <= .50) & (R.ATT >= 25), "bad")]
    BAD = ["INT", "SK", "FUM"]

fsz = R.groupby("fk").size()
big = R.fk.map(fsz) >= 40
def frontier(a, b, sb, valid=None):
    d = R.loc[big, ["fk", a, b]].copy(); d["bb"] = d[b] * sb
    if valid is not None: d = d[valid[d.index]]
    d = d.sort_values(["fk", a, "bb"], ascending=[True, False, False])
    prev = d.groupby("fk")["bb"].cummax().groupby(d.fk).shift(1)
    m = prev.isna() | (d.bb > prev)
    same = lambda k: (d.fk == d.fk.shift(k)) & (d[a] == d[a].shift(k)) & (d.bb == d.bb.shift(k))
    return d[m & ~same(1) & ~same(-1)]
def unique_max(s):
    d = R.loc[big, ["fk", s]]
    mx = d.groupby("fk")[s].transform("max")
    top = d[(d[s] == mx) & (d[s] > 0)]
    top = top[top.fk.map(top.groupby("fk").size()) == 1]
    second = d[d[s] < d.fk.map(d.groupby("fk")[s].max())].groupby("fk")[s].max()
    return top, top.fk.map(second).fillna(0)

_pc = sorted(set([x for p in PAIRS for x in p]))
q90 = R.loc[big, ["fk"] + _pc].copy()
for c in _pc: q90[c] = q90[c].where(q90[c] > 0)
q90 = q90.groupby("fk")[_pc].quantile(0.9).fillna(0)
W = []
for a, b in PAIRS:
    fr = frontier(a, b, 1)
    ok = (fr[a].values >= np.maximum(q90.loc[fr.fk, a].values, 2)) & (fr[b].values >= np.maximum(q90.loc[fr.fk, b].values, 2))
    f = fr[ok]; W.append(pd.DataFrame({"i": f.index, "kind": "pair", "a": a, "b": b, "sb": 1, "ru": 0}))
for s in SINGLE:
    t, ru = unique_max(s); W.append(pd.DataFrame({"i": t.index, "kind": "single", "a": s, "b": "", "sb": 0, "ru": ru.values}))
for a, b, sb, valid, mood in SPECIAL:
    f = frontier(a, b, sb, valid); W.append(pd.DataFrame({"i": f.index, "kind": "pair" if mood == "good" else "badpair", "a": a, "b": b, "sb": sb, "ru": 0}))
for s in BAD:
    t, ru = unique_max(s); W.append(pd.DataFrame({"i": t.index, "kind": "badsingle", "a": s, "b": "", "sb": 0, "ru": ru.values}))
W = pd.concat(W, ignore_index=True)
W = W.join(R.drop(columns=[c for c in ["n", "slot", "month", "dow", "home"] if c in R.columns]), on="i")
W["fsize"] = W.fk.map(fsz).values
print(LG, "wins", len(W), round(time.time() - t0))

# ---------------- render ----------------
TEAMS = pd.read_pickle("work/nba_teams.pkl") if LG == "nba" else None
if LG == "nfl":
    NFLT = {"ARI": "Cardinals", "ATL": "Falcons", "BAL": "Ravens", "BUF": "Bills", "CAR": "Panthers", "CHI": "Bears", "CIN": "Bengals",
            "CLE": "Browns", "DAL": "Cowboys", "DEN": "Broncos", "DET": "Lions", "GB": "Packers", "HOU": "Texans", "IND": "Colts",
            "JAX": "Jaguars", "KC": "Chiefs", "LA": "Rams", "LAC": "Chargers", "LV": "Raiders", "MIA": "Dolphins", "MIN": "Vikings",
            "NE": "Patriots", "NO": "Saints", "NYG": "Giants", "NYJ": "Jets", "PHI": "Eagles", "PIT": "Steelers", "SEA": "Seahawks",
            "SF": "49ers", "TB": "Buccaneers", "TEN": "Titans", "WAS": "Commanders"}
    TEAMS = NFLT
SINCE = "since 2001-02" if LG == "nba" else "since 1999"
MON = {1: "January", 2: "February", 3: "March", 4: "April", 5: "May", 6: "June", 7: "July", 8: "August", 9: "September", 10: "October", 11: "November", 12: "December"}
if LG == "nfl": MON[1] = "January"
DOW = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
SN = ({"PTS": "points", "REB": "rebounds", "AST": "assists", "STL": "steals", "BLK": "blocks", "TOV": "turnovers", "3PM": "threes",
       "3PA": "three-point attempts", "FTM": "free throws made", "OREB": "offensive rebounds", "FGA": "shot attempts", "MISS": "missed shots",
       "PF": "fouls", "MIN": "minutes", "FGM": "field goals"} if LG == "nba" else
      {"PYD": "passing yards", "PTD": "passing TDs", "INT": "interceptions thrown", "CMP": "completions", "ATT": "pass attempts",
       "SK": "sacks taken", "CAR": "carries", "RYD": "rushing yards", "RTD": "rushing TDs", "REC": "catches", "TGT": "targets",
       "REYD": "receiving yards", "RETD": "receiving TDs", "TKL": "tackles", "DSK2": "sacks", "DINT": "interceptions", "PD": "passes defensed",
       "FF": "forced fumbles", "SCRY": "scrimmage yards", "TD": "scrimmage TDs", "FUM": "fumbles lost"})
def val(s, v):
    if s == "DSK2": v = v / 2; return f"{v:g}"
    if s in ("FGP", "3PP", "CMPP"): p = v * 100; return (f"{p:.0f}%" if abs(p - round(p)) < 1e-9 else f"{p:.1f}%")
    if s == "YPC": return f"{v:.2f}"
    return str(int(v))
def window(fk):
    t = fk.split("|"); f = t[0][1:]
    if f == "first": return f"in his first {t[1]} career games", 1.4
    if f == "firstvs": return f"in his first {t[1]} career games vs. the {TEAMS[t[2]]}", (1.0 if int(t[1]) <= 3 else 1.3)
    if f == "sfirst": return f"in his first {t[1]} games of a season", 1.2
    if f == "copp": return f"in his career vs. the {TEAMS[t[1]]}", 0.8
    if f == "cmonth": return f"in his career in {MON[int(t[1])]} games", 0.6
    if f == "cdow": return f"in his career in {DOW[int(t[1])]} games", 0.75
    if f == "cslot": return f"in his career {'as a starter' if t[1] == '1' else 'off the bench'}", (0.6 if t[1] == '1' else 0.9)
    if f.startswith("bage"): return f"before turning {f[4:]}", 1.0
    if f == "smonth": return f"in {MON[int(t[1])]} of a single season", 1.0
    if f == "sopp": return f"vs. the {TEAMS[t[1]]} in a single season", 1.1
    if f == "shome": return f"in {'home' if t[1] == '1' else 'road'} games in a single season", 0.6
    if f == "sdow": return f"in {DOW[int(t[1])]} games in a single season", 0.9
    if f == "sslot": return f"{'as a starter' if t[1] == '1' else 'off the bench'} in a single season", (0.6 if t[1] == '1' else 1.0)
    if f.startswith("sageo"): return f"in a season at age {f[5:]} or older", 1.0
    if f.startswith("sage"): return f"in a season at age {f[4:]} or younger", 1.0
    if f == "game": return "in a single game", 1.0
    if f == "gamevs": return f"in a single game vs. the {TEAMS[t[1]]}", 1.3
    raise ValueError(fk)
def cond(r):
    a, b, sb = r["a"], r["b"], r["sb"]
    if b in ("FGP", "3PP", "CMPP", "YPC"):
        base_n = {"FGP": "shooting", "3PP": "from three", "CMPP": "completion rate", "YPC": "yards per carry"}[b]
        if b == "FGP": return (f"{val(b, r[b])}+ shooting on {int(r[a])}+ shots" if sb > 0 else f"{val(b, r[b])} shooting or worse on {int(r[a])}+ shots")
        if b == "3PP": return f"{val(b, r[b])}+ from three on {int(r[a])}+ attempts"
        if b == "CMPP": return (f"a {val(b, r[b])}+ completion rate on {int(r[a])}+ attempts" if sb > 0 else f"a {val(b, r[b])} completion rate or worse on {int(r[a])}+ attempts")
        return f"{val(b, r[b])}+ yards per carry on {int(r[a])}+ carries"
    left = f"{val(a, r[a])}+ {SN[a]}"
    right = f"{val(b, r[b])}+ {SN[b]}" if sb > 0 else (f"0 {SN[b]}" if r[b] == 0 else f"{val(b, r[b])} or fewer {SN[b]}")
    if a == "3PA" and b == "3PM": return f"{int(r[a])}+ three-point attempts and {int(r[b])} or fewer makes" if r[b] else f"{int(r[a])}+ three-point attempts without a make"
    if a == "ATT" and b == "PTD": return f"{int(r[a])}+ pass attempts and {'no' if r[b] == 0 else str(int(r[b])) + ' or fewer'} touchdown passes"
    return f"{left} and {right}"
def ctx(fk, r):
    f = fk.split("|")[0][1:]
    if f in ("smonth", "sopp", "shome", "sdow", "sslot", "sfirst") or f.startswith("sage"):
        s = int(r["season"]); return f"{s-1}-{str(s)[2:]}" if LG == "nba" else str(s)
    if f in ("game", "gamevs"):
        d = pd.Timestamp(r["date"]).strftime("%b %-d, %Y"); return d + ("" if f == "gamevs" else f" vs. {TEAMS.get(r['opp'], r['opp'])}")
    if f in ("first", "firstvs"): return "through " + pd.Timestamp(r["date"]).strftime("%b %-d, %Y")
    return ""
out = []
for r in W.to_dict("records"):
    fk = r["fk"]; w, wt = window(fk)
    if r["kind"] in ("single", "badsingle"):
        s = r["a"]; txt = f"Most {SN[s]} {w} {SINCE}: {val(s, r[s])}"
        sub = f"next best: {val(s, r['ru'])}" if r["ru"] > 0 else ""; conds = [[s, ">=", float(r[s])]]
    else:
        txt = f"Only player {SINCE} with {cond(r)} {w}"; sub = ""
        conds = [[r["a"], ">=", float(r[r["a"]])], [r["b"], ">=" if r["sb"] > 0 else "<=", float(r[r["b"]])]]
    x = ctx(fk, r); sub = " · ".join([s for s in [x, sub] if s])
    bad = int(r["kind"].startswith("bad"))
    score = wt * (1 + 0.3 * np.log10(r["fsize"])) + (0.45 if r["kind"] in ("pair", "badpair") else 0)
    score += 0.35 * int(hashlib.md5((r["pid"] + fk + r["a"] + r["b"]).encode()).hexdigest()[:6], 16) / 0xffffff
    ft = fk.split("|")[0]
    grp = ft + "|" + ("" if ft[1:] in ("first", "firstvs", "sfirst") and len(fk.split("|")) < 3 else fk.split("|")[-1]) + "|" + r["kind"] + r["a"] + r["b"]
    dt = r.get("date"); dt = pd.Timestamp(dt).strftime("%Y-%m-%d") if ft[1:] in ("game", "gamevs", "first", "firstvs", "sfirst") and not pd.isna(dt) else ""
    out.append(dict(pid=r["pid"], fk=fk, txt=txt, sub=sub, bad=bad, score=score, conds=conds, grp=grp, ftype=ft, date=dt))
X = pd.DataFrame(out)
def weak(c):
    pos = [x for x in c if x[1] == ">=" and x[0] not in ("FGP", "3PP", "CMPP", "YPC")]
    return len(c) > 1 and any(x[2] < 2 for x in pos)
X = X[~X.conds.map(weak)]
if LG == "nfl":
    odd = X.fk.str.match(r"^F[cs]dow\|[124]$")
    X = X[~odd]
X["sig"] = X.conds.map(str) + X["sub"].str.split(" vs. ").str[0]
X = X.sort_values("score", ascending=False).drop_duplicates(["pid", "grp"]).drop_duplicates(["pid", "sig"])
# "Last night's distinctions": earned in the most recent day of games (single-game marks and first-N milestones
# reached that day). They are always kept on the player's page, even past the usual per-player limits.
# The NFL plays across a whole week (Thursday to Monday), so its feed covers the last seven days.
LAST = g.date.max().strftime("%Y-%m-%d")
FROM = (g.date.max() - pd.Timedelta(days=6 if LG == "nfl" else 0)).strftime("%Y-%m-%d")
REC = X[(X.date >= FROM) & (X.date != "") & (X.bad == 0)].sort_values("score", ascending=False)
REC = REC[REC.groupby("pid").cumcount() < 2].head(60)
X["pair"] = X.conds.map(lambda c: "/".join(x[0] for x in c))
X["rk_f"] = X.groupby(["pid", "bad", "ftype"]).cumcount(); X["rk_p"] = X.groupby(["pid", "bad", "pair"]).cumcount()
X = X[(X.rk_f < 4) & (X.rk_p < 5)]
X["rk"] = X.groupby(["pid", "bad"]).cumcount()
X = X[((X.bad == 0) & (X.rk < 30)) | ((X.bad == 1) & (X.rk < 10))]
X = pd.concat([X, REC.loc[REC.index.difference(X.index)]]).sort_values("score", ascending=False)
print(LG, "kept", len(X), X.pid.nunique(), "| recent", len(REC), "on", LAST)

# ---------------- export ----------------
os.makedirs("site", exist_ok=True)
tot = g.groupby("pid").agg(n=("season", "size"), y0=("season", "min"), y1=("season", "max"))
keep = list(tot.index); pidx = {p: i for i, p in enumerate(keep)}
TL = sorted(set(g.opp)); tidx = {t: i for i, t in enumerate(TL)}
day0 = pd.Timestamp("2000-01-01")
I16 = ["PYD", "RYD", "REYD"] if LG == "nfl" else []
U8 = [c for c in S if c not in I16]
gg = g.sort_values(["date", "gid"])
buf = np.array([len(gg)], dtype="<u4").tobytes()
buf += gg.pid.map(pidx).astype("<u2").values.tobytes()
buf += ((gg.date - day0).dt.days + 400).astype("<u2").values.tobytes()   # +400: NFL starts in 1999
for c in I16: buf += gg[c].astype("<i2").values.tobytes()
buf += gg.opp.map(tidx).astype("u1").values.tobytes()
for c in ["home", "slotx"] + U8: buf += gg[c].clip(0, 255).astype("u1").values.tobytes()
import base64
open(f"site/{LG}.txt", "w").write(base64.b64encode(gzip.compress(buf, 9)).decode())
stats = {}; where = {}
for r in X.itertuples():
    sp = dict(specs[r.fk]); sp["conds"] = r.conds
    where[r.Index] = (r.pid, len(stats.setdefault(r.pid, [])))
    stats[r.pid].append([r.txt, r.sub, int(r.bad), sp])
players = []
for p in keep:
    x = P.loc[p]; t = tot.loc[p]
    b = [int(x.by), int(x.bm), int(x.bd)] if not pd.isna(x.by) else None
    nmv = x["name"] if isinstance(x["name"], str) else "Unknown player"
    tm = TEAMS.get(x.team, x.team) if LG == "nba" else NFLT.get(x.team, x.team if isinstance(x.team, str) else "")
    players.append({"id": p, "n": nmv, "b": b, "d": 9999 if x.new else 0, "g": int(t.n), "y": [int(t.y0), int(t.y1)],
                    "t": tm if isinstance(tm, str) else "", "pos": x.pos if isinstance(x.pos, str) else "", "s": stats.get(p, [])})
meta = {"teams": [[t, t, TEAMS.get(t, t)] for t in TL], "players": players,
        "seasons": [int(g.season.min()), int(g.season.max())], "last": g.date.max().strftime("%Y-%m-%d"),
        "recent": {"day": LAST, "from": FROM, "items": [[pidx[where[i][0]], where[i][1]] for i in REC.index]}}
js = json.dumps(meta, separators=(",", ":"), allow_nan=False)
open(f"site/{LG}_players.txt", "w").write(base64.b64encode(gzip.compress(js.encode(), 9)).decode())
print(LG, "files", os.path.getsize(f"site/{LG}.txt") // 1000, "KB", os.path.getsize(f"site/{LG}_players.txt") // 1000, "KB", round(time.time() - t0))
names = P["name"]
for nm in sys.argv[2:]:
    pid = names.index[names == nm][0]
    print("\n=====", nm)
    for r in X[X.pid == pid].itertuples(): print(("  [BAD] " if r.bad else "  ") + r.txt + (f"  ({r.sub})" if r.sub else ""))
