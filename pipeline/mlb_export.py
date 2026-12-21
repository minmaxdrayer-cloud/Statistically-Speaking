import glob as _g
_LY = max(int(p.split("/")[-1][4:]) for p in _g.glob("retro/*/TEAM*"))
import pandas as pd, numpy as np, json, gzip, os, base64
g = pd.read_parquet("work/games.parquet")
reg = pd.read_pickle("work/reg.pkl")
R = pd.read_pickle("work/rendered.pkl")
_, _, specs = pd.read_pickle("work/wins.pkl")
os.makedirs("site", exist_ok=True)
g = g.sort_values(["date", "gid"]).reset_index(drop=True)

tot = g.groupby("pid").agg(pa=("B_PA", "sum"), out=("P_OUT", "sum"), first=("date", "min"), last=("date", "max"))
keep = tot.index
keep = sorted(set(keep) | set(R.pid))
pidx = {p: i for i, p in enumerate(keep)}
# most-played team per player
mt = g[g.pid.isin(pidx)].groupby(["pid", "team"]).size().reset_index(name="n").sort_values("n", ascending=False).drop_duplicates("pid").set_index("pid").team

teams = {}
for line in open(f"retro/{_LY}/TEAM{_LY}"):
    c, lg, city, nick = line.strip().split(",")[:4]
    teams[c] = [city, nick]
teams.update({"ANA": ["Los Angeles", "Angels"], "ATH": ["Athletics", "Athletics"], "WAS": ["Washington", "Nationals/Expos"], "MIA": ["Miami", "Marlins"]})
TEAMS = sorted(set(g.opp))
tidx = {t: i for i, t in enumerate(TEAMS)}

day0 = pd.Timestamp("2000-01-01")
def col(a, dt): return np.ascontiguousarray(np.asarray(a).astype(dt)).tobytes()

def pack(df, cols):
    buf = b""
    n = len(df)
    buf += np.array([n], dtype="<u4").tobytes()
    buf += col(df.pid.map(pidx), "<u2")
    buf += col((df.date - day0).dt.days, "<u2")
    buf += col(df.opp.map(tidx), "u1")
    for c in cols: buf += col(df[c].clip(0, 255), "u1")
    return buf

B = g[(g.B_G > 0) & g.pid.isin(pidx)].copy()
B["slotx"] = B.slot.fillna(0).astype(int) + 16 * (B.seq == 1)
BC = ["home", "slotx", "B_PA", "B_AB", "B_R", "B_H", "B_2B", "B_3B", "B_HR", "B_RBI", "B_BB", "B_SO", "B_SB", "B_HP", "B_SF"]
P = g[(g.P_G > 0) & g.pid.isin(pidx)].copy()
PC = ["home", "P_GS", "P_W", "P_L", "P_SV", "P_OUT", "P_TBF", "P_H", "P_R", "P_ER", "P_HR", "P_BB", "P_SO", "P_HP"]
for name, df, cols in [("bat", B, BC), ("pit", P, PC)]:
    raw = pack(df, cols)
    out = {"bat": "bat", "pit": "pit"}[name]
    open(f"site/{out}.txt", "w").write(base64.b64encode(gzip.compress(raw, 9)).decode())
    print(name, len(df), len(raw) // 1e6, "MB raw", os.path.getsize(f"site/{out}.txt") // 1e3, "KB b64")

# players + stats
stats = {}
for r in R.itertuples():
    sp = dict(specs[r.fk]); sp["conds"] = r.conds
    stats.setdefault(r.pid, []).append([r.txt, r.sub, int(r.bad), sp])
players = []
for p in keep:
    x = reg.loc[p] if p in reg.index else None
    nm = (f"{x.name_first} {x.name_last}" + (f" {x.name_suffix}" if isinstance(x.name_suffix, str) else "")) if x is not None else p
    b = [int(x.birth_year), int(x.birth_month), int(x.birth_day)] if x is not None and not pd.isna(x.birth_year) else None
    d = int(x.mlb_played_first) if x is not None and not pd.isna(x.mlb_played_first) else 0
    t = tot.loc[p]
    if not isinstance(nm, str) or nm.strip() in ("", "nan nan"): nm = p
    players.append({"id": p, "n": nm, "b": b, "d": d, "pa": int(t.pa), "ip": int(t.out) // 3, "y": [int(t["first"].year), int(t["last"].year)],
                    "t": teams[mt.get(p, "NYA")][1] if mt.get(p) in teams else "", "s": stats.get(p, [])})
meta = {"teams": [[t] + teams[t] for t in TEAMS], "players": players,
        "seasons": [int(g.date.dt.year.min()), int(g.date.dt.year.max())], "last": g.date.max().strftime("%Y-%m-%d")}
js = json.dumps(meta, separators=(",", ":"), allow_nan=False)
open("site/players.txt", "w").write(base64.b64encode(gzip.compress(js.encode(), 9)).decode())
print("players", len(players), len(js) // 1e6, "MB raw", os.path.getsize("site/players.txt") // 1e3, "KB b64")
