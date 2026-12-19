"""Cherry-picked stat generator.
For many "families" (a filter + window, e.g. 'first 11 career games vs BAL'),
aggregate every player's totals, then find rows on the Pareto frontier for
stat pairs (no other row is >= on both).  Those are 'only player since 2000' stats.
"""
import pandas as pd, numpy as np, glob, json, time
t0 = time.time()
g = pd.read_parquet("work/games.parquet")
g["season"] = g.date.dt.year
g["month"] = g.date.dt.month
g["dow"] = g.date.dt.dayofweek  # 0=Mon

# ---------- players ----------
reg = pd.concat([pd.read_csv(f, usecols=["key_retro","name_first","name_last","name_suffix","birth_year","birth_month","birth_day","mlb_played_first"], dtype=str) for f in glob.glob("reg/people-*.csv")])
reg = reg[reg.key_retro.isin(set(g.pid))].drop_duplicates("key_retro").set_index("key_retro")
for c in ["birth_year","birth_month","birth_day","mlb_played_first"]:
    reg[c] = pd.to_numeric(reg[c], errors="coerce")
reg["birth_month"] = reg.birth_month.fillna(7); reg["birth_day"] = reg.birth_day.fillna(1)
bdate = pd.to_datetime(dict(year=reg.birth_year, month=reg.birth_month, day=reg.birth_day), errors="coerce")
g["bd"] = g.pid.map(bdate)
# age at game date (whole years)
g["age"] = (g.date.dt.year - g.bd.dt.year - ((g.date.dt.month < g.bd.dt.month) | ((g.date.dt.month == g.bd.dt.month) & (g.date.dt.day < g.bd.dt.day)))).astype("float")
# season age = age on June 30
jy = pd.to_datetime(g.season.astype(str) + "-06-30")
g["sage"] = (g.season - g.bd.dt.year - ((6 < g.bd.dt.month) | ((g.bd.dt.month == 6) & (30 < g.bd.dt.day)))).astype("float")
debut = reg.mlb_played_first
g["new"] = g.pid.map(debut).fillna(0) >= 2000   # debuted 2000+: 'first N career' stats are complete
g = g.sort_values(["date", "gid"]).reset_index(drop=True)

B = g[g.B_G > 0].copy()
P = g[g.P_G > 0].copy()
B["XBH"] = B.B_2B + B.B_3B + B.B_HR
bstats = {"PA":"B_PA","AB":"B_AB","R":"B_R","H":"B_H","2B":"B_2B","3B":"B_3B","HR":"B_HR","RBI":"B_RBI","BB":"B_BB","SO":"B_SO","SB":"B_SB","HBP":"B_HP","SF":"B_SF","TB":"B_TB","XBH":"XBH"}
pstats = {"G":"P_G","GS":"P_GS","W":"P_W","L":"P_L","SV":"P_SV","OUT":"P_OUT","H":"P_H","R":"P_R","ER":"P_ER","HR":"P_HR","BB":"P_BB","SO":"P_SO","HBP":"P_HP","TBF":"P_TBF"}
for k, v in bstats.items(): B[k] = B[v].astype("int32")
for k, v in pstats.items(): P[k] = P[v].astype("int32")
BS = list(bstats); PS = list(pstats)

MONTHS = {3:"March/April",4:"April",5:"May",6:"June",7:"July",8:"August",9:"September",10:"October"}
B.loc[B.month == 3, "month"] = 4; P.loc[P.month == 3, "month"] = 4   # fold March openers into April
DOW = ["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday"]

# ---------- family builders ----------
# each returns DataFrame with pid, stats, meta(season/date/gid) and 'fk' (family key)
specs = {}   # fk -> spec dict (shared with client query engine)
def reg_spec(fk, **s): specs[fk] = s

def first_n(df, S, by, Ns, fkfmt, specbase, new_only=True, keyed=True):
    d = df[df.new] if new_only else df
    gb = by + ["pid"]
    c = d.groupby(gb)[S].cumsum()
    c["n"] = d.groupby(gb).cumcount() + 1
    for col in gb: c[col] = d[col].values
    c["date"] = d.date.values
    out = []
    for N in Ns:
        r = c[c.n == N].copy()
        kb = by if keyed else []
        key_vals = r[kb].astype(str).agg("|".join, axis=1) if kb else ""
        r["fk"] = fkfmt + "|" + str(N) + ("|" + key_vals if kb else "")
        for fk in r.fk.unique():
            parts = fk.split("|")
            sp = dict(specbase, window="first", N=N)
            for i, col in enumerate(kb): sp[col] = parts[2 + i]
            if not keyed: sp["perseason"] = 1
            reg_spec(fk, **sp)
        out.append(r)
    return pd.concat(out)

def career(df, S, by, fkfmt, specbase, extra_mask=None, new_only=False):
    d = df if extra_mask is None else df[extra_mask]
    if new_only: d = d[d.new]
    r = d.groupby(by + ["pid"])[S].sum().reset_index()
    r["fk"] = fkfmt + ("|" + r[by].astype(str).agg("|".join, axis=1) if by else "")
    for fk in r.fk.unique():
        parts = fk.split("|"); sp = dict(specbase, window="career")
        for i, col in enumerate(by): sp[col] = parts[1 + i] if fkfmt.count("|") == 0 else parts[fkfmt.count("|") + 1 + i]
        reg_spec(fk, **sp)
    return r

def season(df, S, by, fkfmt, specbase, extra_mask=None):
    d = df if extra_mask is None else df[extra_mask]
    r = d.groupby(by + ["pid", "season"])[S].sum().reset_index()
    r["fk"] = fkfmt + ("|" + r[by].astype(str).agg("|".join, axis=1) if by else "")
    for fk in r.fk.unique():
        parts = fk.split("|"); sp = dict(specbase, window="season")
        for i, col in enumerate(by): sp[col] = parts[fkfmt.count("|") + 1 + i]
        reg_spec(fk, **sp)
    return r

def build(df, S, role, starts_only_first=False):
    fams = []
    base = {"role": role}
    dfirst = df[df.GS > 0] if (role == "P" and starts_only_first) else df
    fb = dict(base, gs=1) if (role == "P" and starts_only_first) else base
    fams.append(first_n(dfirst, S, [], [5,7,10,11,12,15,20,25,30,40,50,75,100], f"{role}first", fb))
    fams.append(first_n(dfirst, S, ["opp"], [3,5,6,8,10,11,12,15,20,25,30], f"{role}firstvs", fb))
    fams.append(first_n(dfirst, S, ["season"], [5,7,10,12,15,20,25,30], f"{role}sfirst", fb, new_only=False, keyed=False))
    fams.append(career(df, S, ["opp"], f"{role}cvs", base))
    fams.append(career(df, S, ["month"], f"{role}cmon", base))
    fams.append(career(df, S, ["dow"], f"{role}cdow", base))
    if role == "B":
        fams.append(career(df, S, ["slot"], f"{role}cslot", base, extra_mask=df.seq == 1))
    for A in [22, 23, 24, 25]:
        r = career(df, S, [], f"{role}bage{A}", dict(base, agelt=A), extra_mask=df.age < A, new_only=True)
        fams.append(r)
    fams.append(season(df, S, ["month"], f"{role}smon", base))
    fams.append(season(df, S, ["opp"], f"{role}svs", base))
    fams.append(season(df, S, ["home"], f"{role}shome", base))
    fams.append(season(df, S, ["dow"], f"{role}sdow", base))
    if role == "B":
        fams.append(season(df, S, ["slot"], f"{role}sslot", base, extra_mask=df.seq == 1))
    for A in [21, 22, 23, 24]:
        fams.append(season(df, S, [], f"{role}sage{A}", dict(base, sagele=A), extra_mask=df.sage <= A))
    for A in [36, 38, 40]:
        fams.append(season(df, S, [], f"{role}sageo{A}", dict(base, sagege=A), extra_mask=df.sage >= A))
    # single games
    gd = df[df.GS > 0] if role == "P" else df
    gb = dict(base, gs=1) if role == "P" else base
    r = gd[["pid", "date", "opp"] + S].copy(); r["fk"] = f"{role}game"; reg_spec(f"{role}game", **dict(gb, window="game"))
    fams.append(r)
    r = gd[["pid", "date", "opp"] + S].copy(); r["fk"] = f"{role}gamevs|" + r.opp
    for o in r.opp.unique(): reg_spec(f"{role}gamevs|{o}", **dict(gb, window="game", opp=o))
    fams.append(r)
    out = pd.concat(fams, ignore_index=True)
    return out

print("loaded", time.time() - t0)
RB = build(B, BS, "B")
print("batting rows", len(RB), time.time() - t0)
RP = build(P, PS, "P", starts_only_first=True)
print("pitching rows", len(RP), time.time() - t0)

# ---------- pairs ----------
def add_rates(R, role):
    if role == "B":
        R["AVG"] = np.where(R.AB > 0, R.H / R.AB.clip(lower=1), 0)
        ob = (R.H + R.BB + R.HBP) / (R.AB + R.BB + R.HBP + R.SF).clip(lower=1)
        R["OPS"] = ob + np.where(R.AB > 0, R.TB / R.AB.clip(lower=1), 0)
    else:
        R["ERA"] = np.where(R.OUT > 0, R.ER * 27 / R.OUT.clip(lower=1), 99)
add_rates(RB, "B"); add_rates(RP, "P")

# (a, b, sign_b, kind, validity)  sign_b=-1 -> lower b is better
BPAIRS = [("H","RBI"),("HR","RBI"),("H","HR"),("HR","BB"),("H","SB"),("HR","SB"),("XBH","RBI"),("R","SB"),
          ("H","BB"),("2B","HR"),("TB","BB"),("R","RBI"),("3B","SB"),("R","HR"),("2B","RBI")]
PPAIRS = [("SO","W"),("OUT","SO"),("W","SV")]
BSINGLE = ["H","HR","RBI","R","BB","XBH","TB","SB","2B","3B"]
PSINGLE = ["SO","W","SV","OUT"]

wins = []
def frontier(R, a, b, sb, tag, valid=None, minfam=50):
    """rows where no other row in same family has a>= and (sb*b)>= (strict frontier)."""
    d = R[["fk","pid",a,b]].copy()
    d["bb"] = d[b] * sb
    d["_i"] = R.index
    if valid is not None: d = d[valid.loc[d._i].values]
    fs = R.groupby("fk").size()
    d = d[d.fk.map(fs) >= minfam]
    d = d.sort_values(["fk", a, "bb"], ascending=[True, False, False])
    prev = d.groupby("fk")["bb"].cummax().groupby(d.fk).shift(1)
    m = prev.isna() | (d.bb > prev)
    # exclude exact duplicate (a,b) of the previous row (ties are not unique)
    dup = (d.fk == d.fk.shift(1)) & (d[a] == d[a].shift(1)) & (d.bb == d.bb.shift(1))
    dupn = (d.fk == d.fk.shift(-1)) & (d[a] == d[a].shift(-1)) & (d.bb == d.bb.shift(-1))
    fr = d[m & ~dup & ~dupn]
    # a-ties: a later row with same a but lower b is dominated already; a row whose a ties the next row with higher b handled by sort.
    return fr

def run(R, role, pairs, singles):
    fsz = R.groupby("fk").size()
    q90 = R.groupby("fk")[list(set([x for p in pairs for x in p] + singles))].quantile(0.9)
    out = []
    for a, b in pairs:
        fr = frontier(R, a, b, 1, "pair")
        qa = q90.loc[fr.fk, a].values; qb = q90.loc[fr.fk, b].values
        ok = (fr[a].values >= np.maximum(qa, 1)) & (fr[b].values >= np.maximum(qb, 1))
        f = fr[ok]
        out.append(pd.DataFrame({"i": f._i, "kind": "pair", "a": a, "b": b, "sb": 1}))
    for s in singles:
        d = R[["fk", s]].copy(); d = d[d.fk.map(fsz) >= 50]
        mx = d.groupby("fk")[s].transform("max")
        cnt = d[d[s] == mx].groupby("fk").size()
        top = d[(d[s] == mx) & (d.fk.map(cnt) == 1) & (d[s] > 0)]
        # runner-up
        second = d[d[s] < d.fk.map(d.groupby("fk")[s].max())].groupby("fk")[s].max()
        out.append(pd.DataFrame({"i": top.index, "kind": "single", "a": s, "b": "", "sb": 0, "ru": top.fk.map(second).fillna(0).values}))
    # special pairs with validity
    if role == "B":
        sp = [("H", "SO", -1, R.SO <= R.H / 4, "good"),
              ("PA", "AVG", 1, (R.AVG >= .330) & (R.PA >= 30), "good"),
              ("PA", "OPS", 1, (R.OPS >= 1.0) & (R.PA >= 30), "good"),
              ("PA", "H", -1, (R.H <= R.PA * .06) & (R.PA >= 15), "bad"),
              ("PA", "AVG", -1, (R.AVG <= .150) & (R.PA >= 40), "bad")]
        bad_single = ["SO"]
    else:
        sp = [("SO", "BB", -1, (R.BB <= R.SO / 5) & (R.SO >= 15), "good"),
              ("OUT", "ER", -1, (R.ERA <= 2.0) & (R.OUT >= 30), "good"),
              ("OUT", "H", -1, (R.H * 27 / R.OUT.clip(lower=1) <= 6) & (R.OUT >= 30), "good"),
              ("SO", "H", -1, (R.H <= R.SO / 2) & (R.SO >= 8), "good"),
              ("OUT", "ERA", 1, (R.ERA >= 7.0) & (R.OUT >= 60), "bad")]
        bad_single = ["ER", "HR", "BB", "L"]
    for a, b, sb, valid, mood in sp:
        fr = frontier(R, a, b, sb, "sp", valid=valid)
        out.append(pd.DataFrame({"i": fr._i, "kind": "pair" if mood == "good" else "badpair", "a": a, "b": b, "sb": sb}))
    for s in bad_single:
        d = R[["fk", s]].copy(); d = d[d.fk.map(fsz) >= 50]
        mx = d.groupby("fk")[s].transform("max")
        cnt = d[d[s] == mx].groupby("fk").size()
        top = d[(d[s] == mx) & (d.fk.map(cnt) == 1) & (d[s] > 0)]
        second = d[d[s] < d.fk.map(d.groupby("fk")[s].max())].groupby("fk")[s].max()
        out.append(pd.DataFrame({"i": top.index, "kind": "badsingle", "a": s, "b": "", "sb": 0, "ru": top.fk.map(second).fillna(0).values}))
    W = pd.concat(out, ignore_index=True)
    W = W.join(R[["fk", "pid", "season", "date", "opp"] + [c for c in R.columns if c in (BS if role == "B" else PS) or c in ("AVG", "OPS", "ERA")]], on="i", rsuffix="_r")
    W["role"] = role
    W["fsize"] = W.fk.map(fsz).values
    return W

WB = run(RB, "B", BPAIRS, BSINGLE); print("batting wins", len(WB), time.time() - t0)
WP = run(RP, "P", PPAIRS, PSINGLE); print("pitching wins", len(WP), time.time() - t0)
pd.to_pickle((WB, WP, specs), "work/wins.pkl")
reg.to_pickle("work/reg.pkl")
print("done", time.time() - t0)
