"""Every MLB plate appearance since 2000, one byte each, in the same order as the hitter game rows in
site/bat.txt (each game row's plate appearances follow one another). Lets the site count a hitter's
first N at-bats or plate appearances exactly. Writes site/pa.txt.
byte = outcome code (bits 0-3) | RBI (bits 4-6)
codes: 0 out in an at-bat, 1 strikeout, 2 single, 3 double, 4 triple, 5 home run, 6 walk, 7 hit by pitch,
       8 sacrifice fly, 9 sacrifice bunt, 10 other (catcher's interference), 12 intentional walk"""
import pandas as pd, numpy as np, glob, gzip, base64, os

cols = ["gid", "batter", "etype", "bev", "ab", "hit", "sh", "sf", "rbi"]
ev = pd.concat([pd.read_csv(f, header=None, names=cols, dtype={"gid": str, "batter": str}) for f in sorted(glob.glob("events/*.csv"))], ignore_index=True)
ev["order"] = np.arange(len(ev))
code = np.full(len(ev), 10, dtype=np.uint8)
ab = ev.ab.eq("T").values
code[ab] = 0
code[ev.etype.eq(3).values] = 1
for h in (1, 2, 3, 4): code[ev.hit.eq(h).values] = 1 + h
code[ev.etype.eq(14).values] = 6
code[ev.etype.eq(15).values] = 12
code[ev.etype.eq(16).values] = 7
code[ev.sf.eq("T").values] = 8
code[ev.sh.eq("T").values & ~ab] = 9
ev["b"] = (code | (np.minimum(ev.rbi.values, 7) << 4).astype(np.uint8)).astype(np.uint8)

# hitter game rows, in exactly the order mlb_export.py writes them
g = pd.read_parquet("work/games.parquet").sort_values(["date", "gid"]).reset_index(drop=True)
B = g[g.B_G > 0][["gid", "pid", "B_PA", "B_AB", "B_H", "B_HR", "B_BB", "B_SO", "B_RBI"]].reset_index(drop=True)

ev = ev.sort_values(["gid", "batter", "order"]).reset_index(drop=True)
grp = ev.groupby(["gid", "batter"], sort=False)
first = grp.cumcount() == 0
starts = pd.DataFrame({"gid": ev.gid[first].values, "pid": ev.batter[first].values, "start": np.flatnonzero(first.values)})
starts["n"] = grp.size().values
B = B.merge(starts, on=["gid", "pid"], how="left")
B["n"] = B.n.fillna(0).astype(int); B["start"] = B.start.fillna(0).astype(int)
bad = (B.n != B.B_PA).sum()
print(f"plate appearances: {len(ev):,}; game rows: {len(B):,}; rows whose count disagrees with the box score: {bad}")
assert bad == 0, "play-by-play and box-score plate appearances disagree"

idx = np.repeat(B.start.values, B.n.values) + (np.arange(B.n.sum()) - np.repeat(np.cumsum(B.n.values) - B.n.values, B.n.values))
stream = ev.b.values[idx]
# check totals against the box scores
c, r = stream & 15, stream >> 4
assert int(np.isin(c, [0, 1, 2, 3, 4, 5]).sum()) == int(B.B_AB.sum()), "at-bats disagree"
assert int(np.isin(c, [2, 3, 4, 5]).sum()) == int(B.B_H.sum()), "hits disagree"
assert int((c == 5).sum()) == int(B.B_HR.sum()), "home runs disagree"
assert int(np.isin(c, [6, 12]).sum()) == int(B.B_BB.sum()), "walks disagree"
assert int((c == 1).sum()) == int(B.B_SO.sum()), "strikeouts disagree"
print("totals match the box scores: AB, H, HR, BB, SO", "| RBI", int(r.sum()), "vs", int(B.B_RBI.sum()))
raw = np.array([len(stream)], dtype="<u4").tobytes() + stream.tobytes()
open("site/pa.txt", "w").write(base64.b64encode(gzip.compress(raw, 9)).decode())
print("site/pa.txt", os.path.getsize("site/pa.txt") // 1000, "KB")
