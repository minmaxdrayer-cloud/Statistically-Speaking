import glob as _g
_LY = max(int(p.split("/")[-1][4:]) for p in _g.glob("retro/*/TEAM*"))
import pandas as pd, numpy as np, json, hashlib, sys
WB, WP, specs = pd.read_pickle("work/wins.pkl")
reg = pd.read_pickle("work/reg.pkl")

teams = {}
for line in open(f"retro/{_LY}/TEAM{_LY}"):
    c, lg, city, nick = line.strip().split(",")[:4]
    teams[c] = nick
teams.update({"ANA": "Angels", "ATH": "Athletics", "WAS": "Nationals/Expos", "MIA": "Marlins"})
MON = {4: "March/April", 5: "May", 6: "June", 7: "July", 8: "August", 9: "September", 10: "October"}
DOW = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
ORD = {1: "leadoff", 2: "2nd", 3: "3rd", 4: "cleanup", 5: "5th", 6: "6th", 7: "7th", 8: "8th", 9: "9th"}

SN = {"B": {"H": "hits", "HR": "home runs", "RBI": "RBI", "R": "runs", "BB": "walks", "XBH": "extra-base hits", "TB": "total bases",
            "SB": "stolen bases", "2B": "doubles", "3B": "triples", "SO": "strikeouts", "PA": "plate appearances"},
      "P": {"SO": "strikeouts", "W": "wins", "SV": "saves", "OUT": "innings", "H": "hits allowed", "ER": "earned runs",
            "BB": "walks", "HR": "home runs allowed", "L": "losses"}}

def ip(o): o = int(o); return f"{o//3}" + (f".{o%3}" if o % 3 else "")
def val(role, s, v):
    if s == "OUT": return ip(v)
    if s == "AVG": return f"{v:.3f}".lstrip("0")
    if s == "OPS": return f"{v:.3f}" if v >= 1 else f"{v:.3f}".lstrip("0")
    if s == "ERA": return f"{v:.2f}"
    return str(int(v))

def window(fk, role, r):
    t = fk.split("|"); f = t[0][1:]
    he = "games" if role == "B" else "appearances"
    st = "starts" if role == "P" else "games"
    sp = specs[fk]
    if f == "first": return f"in his first {t[1]} career {st}", 1.4
    if f == "firstvs": return f"in his first {t[1]} career {st} vs. the {teams[t[2]]}", (1.0 if int(t[1]) <= 5 else 1.3)
    if f == "sfirst": return f"in his first {t[1]} {st} of a season", 1.2
    if f == "cvs": return f"in his career vs. the {teams[t[1]]}", 0.8
    if f == "cmon": return f"in his career in {MON[int(t[1])]} {'games' if role=='B' else 'outings'}", 0.6
    if f == "cdow": return f"in his career in {DOW[int(t[1])]} games", 0.75
    if f == "cslot": return f"in his career batting {ORD[int(t[1])]}", 0.8
    if f.startswith("bage"): return f"before turning {f[4:]}", 1.0
    if f == "smon": return f"in {MON[int(t[1])]} of a single season", 1.0
    if f == "svs": return f"vs. the {teams[t[1]]} in a single season", 1.1
    if f == "shome": return f"in {'home' if t[1]=='1' else 'road'} games in a single season", 0.6
    if f == "sdow": return f"in {DOW[int(t[1])]} games in a single season", 0.9
    if f == "sslot": return f"batting {ORD[int(t[1])]} in a single season", 0.9
    if f.startswith("sageo"): return f"in a season at age {f[5:]} or older", 1.0
    if f.startswith("sage"): return f"in a season at age {f[4:]} or younger", 1.0
    if f == "game": return ("in a single game" if role == "B" else "in a single start"), 1.0
    if f == "gamevs": return (f"in a single game vs. the {teams[t[1]]}" if role == "B" else f"in a single start vs. the {teams[t[1]]}"), 1.3
    raise ValueError(fk)

def cond(role, r):
    a, b, sb = r.a, r.b, r.sb
    n = SN[role]
    if r.kind in ("single", "badsingle"):
        return None
    if b == "AVG":
        return (f"a {val(role,'AVG',r.AVG)}+ average in {int(r.PA)}+ plate appearances" if sb > 0 else
                f"a {val(role,'AVG',r.AVG)} average or worse in {int(r.PA)}+ plate appearances")
    if b == "OPS": return f"a {val(role,'OPS',r.OPS)}+ OPS in {int(r.PA)}+ plate appearances"
    if b == "ERA": return f"an ERA of {val(role,'ERA',r.ERA)} or worse over {ip(r.OUT)}+ innings"
    if a == "PA" and b == "H": return f"{int(r.PA)}+ plate appearances and {int(r.H)} or fewer hits" if r.H > 0 else f"{int(r.PA)} plate appearances without a hit"
    av, bv = val(role, a, r[a]), val(role, b, r[b])
    left = f"{av}+ {n[a]}"
    if sb > 0: right = f"{bv}+ {n[b]}"
    else: right = (f"0 {n[b]}" if r[b] == 0 else f"{bv} or fewer {n[b]}")
    return f"{left} and {right}"

def ctx(fk, r):
    f = fk.split("|")[0][1:]
    if f in ("smon", "svs", "shome", "sdow", "sslot") or f.startswith("sage") or f == "sfirst":
        return str(int(r.season))
    if f in ("game", "gamevs"):
        d = pd.Timestamp(r.date); s = d.strftime("%b %-d, %Y")
        return s + ("" if f == "gamevs" else f" vs. {teams.get(r.opp, r.opp)}")
    if f in ("first", "firstvs"):
        return "through " + pd.Timestamp(r.date).strftime("%b %-d, %Y")
    return ""

class Row(dict):
    __getattr__ = dict.__getitem__
    def _asdict(self): return self

def render(W):
    out = []
    for rec in W.to_dict('records'):
        r = Row(rec)
        role = r.role
        if r.fk.split("|")[0][1:] in ("cslot","sslot") and r.fk.split("|")[1] == "0": continue
        w, wt = window(r.fk, role, r)
        if r.kind in ("single", "badsingle"):
            s = r.a; nm = SN[role][s]
            v = val(role, s, getattr(r, s if s != "2B" and s != "3B" else "_" + s, None)) if False else val(role, s, r._asdict()[s])
            txt = f"Most {nm} {w} since 2000: {v}"
            sub = f"next best: {val(role, s, r.ru)}" if r.ru > 0 else ""
            conds = [[s, ">=", float(r._asdict()[s])]]
        else:
            c = cond(role, r)
            txt = f"Only player since 2000 with {c} {w}"
            sub = ""
            d = r._asdict()
            if r.b in ("AVG", "OPS", "ERA"):
                conds = [[r.a, ">=", float(d[r.a])], [r.b, ">=" if r.sb > 0 else "<=", float(d[r.b])]]
            else:
                conds = [[r.a, ">=", float(d[r.a])], [r.b, ">=" if r.sb > 0 else "<=", float(d[r.b])]]
        x = ctx(r.fk, r)
        sub = " · ".join([s for s in [x, sub] if s])
        bad = r.kind.startswith("bad") or (r.kind == "single" and False)
        score = wt * (1 + 0.3 * np.log10(r.fsize)) + (0.45 if r.kind in ("pair", "badpair") else 0)
        h = int(hashlib.md5((r.pid + r.fk + r.a + r.b).encode()).hexdigest()[:6], 16) / 0xffffff
        score += 0.35 * h
        out.append(dict(pid=r.pid, role=role, fk=r.fk, txt=txt, sub=sub, bad=int(bad), score=round(score, 3), conds=conds,
                        grp=r.fk.split("|")[0] + "|" + ("" if r.fk.split("|")[0][1:] in ("first", "firstvs", "sfirst") and len(r.fk.split("|")) < 3 else r.fk.split("|")[-1]) + "|" + r.kind + r.a + r.b))
    return pd.DataFrame(out)

R = pd.concat([render(WB), render(WP)], ignore_index=True)
# pick per player: dedupe groups (e.g. same opp, different N), cap per family type and stat pair
G0 = pd.read_parquet("work/games.parquet", columns=["pid", "B_PA", "P_OUT"])
pa = G0.groupby("pid").B_PA.sum(); po = G0.groupby("pid").P_OUT.sum()
R = R[~((R.role == "B") & ((R.pid.map(pa).fillna(0) < 300) | (R.pid.map(po).fillna(0) > R.pid.map(pa).fillna(0))))]
def weak(c, fk):
    if len(c) < 2: return False
    pos = [x for x in c if x[1] == ">=" and x[0] not in ("AVG", "OPS", "ERA")]
    if any(x[2] < 2 for x in pos): return True
    if "game" in fk.split("|")[0] and any(x[0] == "W" for x in c): return True
    return False
R = R[~R.apply(lambda r: weak(r.conds, r.fk), axis=1)]
R = R.sort_values("score", ascending=False)
R["ftype"] = R.fk.str.split("|").str[0]
R = R.drop_duplicates(["pid", "grp"])
R["pair"] = R.conds.map(lambda c: "/".join(x[0] for x in c))
R["rk_f"] = R.groupby(["pid", "bad", "ftype"]).cumcount()
R["rk_p"] = R.groupby(["pid", "bad", "pair"]).cumcount()
R = R[(R.rk_f < 4) & (R.rk_p < 5)]
R["rk"] = R.groupby(["pid", "bad"]).cumcount()
R = R[((R.bad == 0) & (R.rk < 30)) | ((R.bad == 1) & (R.rk < 10))]
R.to_pickle("work/rendered.pkl")
print(len(R), R.pid.nunique())
nm = (reg.name_first.fillna("") + " " + reg.name_last.fillna(""))
for p in sys.argv[1:]:
    print("\n=====", nm.get(p, p))
    for r in R[R.pid == p].itertuples():
        print(("  [BAD] " if r.bad else "  ") + r.txt + (f"  ({r.sub})" if r.sub else ""))
