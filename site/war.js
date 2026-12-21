// Stat War: search every split of two players' games for categories where the chosen player
// comes out ahead, and rank them by how surprising and specific they are.
// Every finding is a true statement about the regular-season data.
(function (root) {
  const DOWN = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
  const DSH = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
  const ORD = { 1: "leading off", 2: "batting second", 3: "batting third", 4: "batting cleanup", 5: "batting fifth", 6: "batting sixth", 7: "batting seventh", 8: "batting eighth", 9: "batting ninth" };
  const ORDS = { 1: "Leadoff", 2: "Batting 2nd", 3: "Batting 3rd", 4: "Cleanup", 5: "Batting 5th", 6: "Batting 6th", 7: "Batting 7th", 8: "Batting 8th", 9: "Batting 9th" };

  // kind: count (total), pg (per game), rate (higher better, needs denominator), low (lower better)
  // [stat, kind, noun, short label, denominator, minimum]
  const DEFS = {
    B: [["HR", "count", "home runs", "HR"], ["H", "count", "hits", "Hits"], ["RBI", "count", "runs batted in", "RBI"], ["R", "count", "runs scored", "Runs"],
        ["OPS", "rate", "OPS", "OPS", "PA", 25], ["AVG", "rate", "batting average", "AVG", "AB", 25], ["SB", "count", "stolen bases", "SB"],
        ["XBH", "count", "extra-base hits", "XBH"], ["BB", "count", "walks", "BB"], ["2B", "count", "doubles", "2B"], ["3B", "count", "triples", "3B"],
        ["SLG", "rate", "slugging percentage", "SLG", "AB", 25], ["OBP", "rate", "on-base percentage", "OBP", "PA", 25], ["SO", "low", "strikeout rate", "K%", "PA", 25]],
    P: [["SO", "count", "strikeouts", "K"], ["W", "count", "wins", "Wins"], ["ERA", "low", "earned run average", "ERA", "OUT", 45],
        ["WHIP", "low", "WHIP", "WHIP", "OUT", 45], ["K9", "rate", "strikeouts per nine innings", "K/9", "OUT", 45], ["OUT", "count", "innings pitched", "IP"], ["SV", "count", "saves", "Saves"]],
    N: [["PTS", "count", "points", "PTS"], ["PTS", "pg", "points", "PPG"], ["REB", "count", "rebounds", "REB"], ["AST", "count", "assists", "AST"],
        ["REB", "pg", "rebounds", "RPG"], ["AST", "pg", "assists", "APG"], ["3PM", "count", "three-pointers", "3PM"], ["STL", "count", "steals", "STL"],
        ["BLK", "count", "blocked shots", "BLK"], ["FGP", "rate", "field-goal percentage", "FG%", "FGA", 20], ["3PP", "rate", "three-point percentage", "3P%", "3PA", 10],
        ["FTP", "rate", "free-throw percentage", "FT%", "FTA", 10], ["3PM", "pg", "three-pointers", "3PM/G"], ["TOV", "low", "turnovers", "TOV/G", "G", 3],
        ["OREB", "count", "offensive rebounds", "OREB"], ["FTM", "count", "free throws made", "FTM"]],
    F: [["PTD", "count", "passing touchdowns", "Pass TD"], ["PYD", "count", "passing yards", "Pass Yds"], ["PYD", "pg", "passing yards", "Pass Yds/G"],
        ["CMPP", "rate", "completion percentage", "Comp %", "ATT", 30], ["INT", "low", "interception rate", "INT %", "ATT", 40],
        ["RTD", "count", "rushing touchdowns", "Rush TD"], ["RYD", "count", "rushing yards", "Rush Yds"], ["RYD", "pg", "rushing yards", "Rush Yds/G"],
        ["YPC", "rate", "yards per carry", "Yds/Carry", "CAR", 15], ["REC", "count", "receptions", "Rec"], ["REYD", "count", "receiving yards", "Rec Yds"],
        ["RETD", "count", "receiving touchdowns", "Rec TD"], ["TD", "count", "scrimmage touchdowns", "Scrim TD"], ["SCRY", "count", "scrimmage yards", "Scrim Yds"],
        ["DSK2", "count", "sacks", "Sacks"], ["DINT", "count", "interceptions", "INT"], ["TKL", "count", "tackles", "Tackles"], ["FF", "count", "forced fumbles", "FF"],
        ["FUM", "low", "fumbles lost", "Fum/G", "G", 3]],
  };
  // franchises (team mode)
  DEFS.TM = [["W", "count", "wins", "Wins"], ["R", "count", "runs", "Runs"], ["HR", "count", "home runs", "HR"], ["WPCT", "rate", "winning percentage", "Win %", "G", 3],
    ["RA", "low", "runs allowed", "RA/G", "G", 3], ["ERA", "low", "team ERA", "ERA", "OUT", 45], ["SB", "count", "stolen bases", "SB"],
    ["PSO", "count", "pitching strikeouts", "Pitch K"], ["H", "count", "hits", "Hits"]];
  DEFS.TN = [["W", "count", "wins", "Wins"], ["PTS", "pg", "points", "PPG"], ["WPCT", "rate", "winning percentage", "Win %", "G", 3],
    ["PA", "low", "points allowed", "Opp PPG", "G", 3], ["3PM", "count", "three-pointers", "3PM"], ["AST", "count", "assists", "AST"],
    ["REB", "count", "rebounds", "REB"], ["BLK", "count", "blocked shots", "BLK"], ["STL", "count", "steals", "STL"],
    ["FGP", "rate", "field-goal percentage", "FG%", "FGA", 100], ["3PP", "rate", "three-point percentage", "3P%", "3PA", 50], ["TOV", "low", "turnovers", "TOV/G", "G", 3]];
  DEFS.TF = [["W", "count", "wins", "Wins"], ["PF", "count", "points", "Points"], ["WPCT", "rate", "winning percentage", "Win %", "G", 2],
    ["PA", "low", "points allowed", "Opp PPG", "G", 2], ["PTD", "count", "passing touchdowns", "Pass TD"], ["RTD", "count", "rushing touchdowns", "Rush TD"],
    ["RYD", "count", "rushing yards", "Rush Yds"], ["PYD", "count", "passing yards", "Pass Yds"], ["DSK2", "count", "sacks", "Sacks"],
    ["DINT", "count", "interceptions", "INT"], ["FUM", "low", "fumbles lost", "Fum/G", "G", 2]];
  const PCT = new Set(["FGP", "3PP", "FTP", "CMPP"]);

  function total(role, t, s) { return root.Engine.stat(role, t, s); }
  function value(role, t, d) {
    const [s, kind, , , den] = d;
    if (kind === "count") return total(role, t, s);
    if (kind === "pg") return t.G ? total(role, t, s) / t.G : 0;
    if (kind === "rate") return total(role, t, s);
    if (s === "ERA" || s === "WHIP") return total(role, t, s);
    return t[den] ? total(role, t, s) / t[den] : 0;      // per-denominator rate
  }
  function qualifies(role, t, d) {
    const [, kind, , , den, min] = d;
    if (kind === "rate" || kind === "low") return (den === "G" ? t.G : t[den]) >= min;
    if (kind === "pg") return t.G >= (role === "F" ? 2 : 3);
    return true;
  }
  function show(role, d, v) {
    const [s, kind] = d;
    if (kind === "pg") return v.toFixed(1);
    if (kind === "low" && (s === "PA" || s === "RA")) return v.toFixed(1);
    if (kind === "low" && s !== "ERA" && s !== "WHIP") return s === "TOV" || s === "FUM" ? v.toFixed(2) : (v * 100).toFixed(1) + "%";
    if (s === "WPCT") return v.toFixed(3).replace(/^0/, "");
    if (PCT.has(s)) return (v * 100).toFixed(1) + "%";
    if (s === "OUT") return Math.floor(v / 3) + (v % 3 ? "." + (v % 3) : "");
    if (s === "DSK2") return String(v / 2);
    if (s === "AVG" || s === "OBP" || s === "SLG") return v.toFixed(3).replace(/^0/, "");
    if (s === "OPS") return v >= 1 ? v.toFixed(3) : v.toFixed(3).replace(/^0/, "");
    if (s === "ERA" || s === "WHIP" || s === "K9" || s === "YPC") return v.toFixed(2);
    return Math.round(v).toLocaleString("en-US");
  }
  function sum(rows, SUM) {
    const t = { G: rows.length }; for (const s of SUM) t[s] = 0;
    for (const r of rows) for (const s of SUM) t[s] += r[s];
    return t;
  }

  // ctx: {since:"since 1999", sl:y=>label, team:i=>"Giants", month:m=>"October", firstNok:bool, minG}
  function war(eng, role, a, b, ctx) {
    const SUM = root.Engine.ROLES[role].sum, defs = DEFS[role];
    const A = eng.rows(role, a), B = eng.rows(role, b);
    if (!A.length || !B.length) return { wins: 0, findings: [], none: !A.length ? "a" : "b" };
    const TA = sum(A, SUM), TB = sum(B, SUM);
    const minG = ctx.minG || 2;

    // candidate subsets: lists of [attribute, value]
    const vals = (rows, k) => { const m = new Map(); for (const r of rows) if (r[k] !== 0 || k === "home" || k === "w" || k === "opp") m.set(r[k], (m.get(r[k]) || 0) + 1); return m; };
    const both = k => { const x = vals(A, k), y = vals(B, k), out = []; for (const [v, n] of x) if (n >= 1 && (y.get(v) || 0) >= 1) out.push(v); return out; };
    const dims = { home: both("home"), w: both("w"), mo: both("mo"), opp: both("opp"), y: both("y"),
      slot: role === "B" || role === "N" ? both("slot").filter(v => v) : [], sage: both("sage").filter(v => !isNaN(v)) };
    const subsets = [[]];
    for (const k of ["home", "w", "mo", "opp", "y", "slot", "sage"]) for (const v of dims[k]) subsets.push([[k, v]]);
    const pairs = [["home", "w"], ["home", "opp"], ["opp", "w"], ["mo", "w"], ["opp", "mo"], ["home", "mo"], ["slot", "home"], ["slot", "w"]];
    for (const [k1, k2] of pairs) for (const v1 of dims[k1]) for (const v2 of dims[k2]) subsets.push([[k1, v1], [k2, v2]]);
    for (const v1 of dims.home) for (const v2 of dims.w) for (const v3 of dims.mo) subsets.push([["home", v1], ["w", v2], ["mo", v3]]);
    if (ctx.firstNok) for (const n of role === "F" ? [2, 3, 4, 5, 8, 10, 16, 25] : [5, 10, 15, 20, 30, 50, 82, 100])
      if (A.length >= n && B.length >= n) subsets.push([["first", n]]);

    const filt = (rows, sub) => {
      let r = rows;
      for (const [k, v] of sub) r = k === "first" ? r.slice(0, v) : r.filter(x => x[k] === v);
      return r;
    };
    const overall = defs.map(d => [value(role, TA, d), value(role, TB, d)]);
    const cand = []; let wins = 0;
    for (const sub of subsets) {
      const ra = filt(A, sub), rb = filt(B, sub);
      if (ra.length < (sub.length ? minG : 1) || rb.length < (sub.length ? minG : 1)) continue;
      const ta = sum(ra, SUM), tb = sum(rb, SUM);
      defs.forEach((d, di) => {
        if (!qualifies(role, ta, d) || !qualifies(role, tb, d)) return;
        const va = value(role, ta, d), vb = value(role, tb, d), low = d[1] === "low";
        if (show(role, d, va) === show(role, d, vb)) return;
        const better = low ? va < vb : va > vb;
        if (!better) return;
        if (d[1] === "count" && va < (d[0] === "OUT" ? 6 : d[0] === "DSK2" ? 2 : 2)) return;
        if (low && d[4] === "G" && d[0] !== "PA" && d[0] !== "RA" && (vb < (d[0] === "TOV" ? 1 : 0.15) || vb - va < vb * 0.25)) return;
        wins++;
        const e = d[1] === "count" ? 0.05 : 0.01;
        const [oa, ob] = overall[di];
        const gA = TA.G, gB = TB.G;
        const na = d[1] === "count" ? oa / gA : oa, nb = d[1] === "count" ? ob / gB : ob;
        let u = low ? Math.log((na + e) / (nb + e)) : Math.log((nb + e) / (na + e));
        u = Math.max(-1, Math.min(2.5, u));
        let m = low ? Math.log((vb + e) / (va + e)) : Math.log((va + e) / (vb + e));
        m = Math.max(0, Math.min(1.5, m));
        const spec = [0, 0.8, 1.4, 1.6][sub.length];
        const score = 1.3 * u + 1.0 * m + spec + (Math.min(ra.length, rb.length) >= 3 ? 0.3 : 0) + 0.4 * (1 - di / defs.length);
        cand.push({ score, sub, d, va, vb, ga: ra.length, gb: rb.length, di });
      });
    }
    cand.sort((x, y) => y.score - x.score);
    const perStat = {}, perSig = {}, perKey = {}, usedSub = new Set(), findings = [];
    for (const c of cand) {
      const sk = c.d[0] + c.d[1], sig = c.sub.map(x => x[0]).sort().join("+") || "all", subk = JSON.stringify(c.sub);
      const keys = c.sub.map(x => x[0]);
      if ((perStat[sk] || 0) >= 2 || (perSig[sig] || 0) >= 3 || usedSub.has(subk)) continue;
      if (keys.some(k => (perKey[k] || 0) >= (k === "slot" ? 2 : 5))) continue;
      perStat[sk] = (perStat[sk] || 0) + 1; perSig[sig] = (perSig[sig] || 0) + 1; usedSub.add(subk);
      for (const k of keys) perKey[k] = (perKey[k] || 0) + 1;
      findings.push(describe(role, c, ctx));
      if (findings.length >= 12) break;
    }
    return { wins, findings, TA, TB };
  }

  function phrase(sub, role, ctx) {
    const p = Object.fromEntries(sub);
    let lead = "";
    if (p.y != null) lead = `During the ${ctx.sl(p.y)} season`;
    else if (p.sage != null) lead = `In their age-${p.sage} seasons`;
    else if (p.first != null) lead = `Over the first ${p.first} games of their careers`;
    else lead = ctx.since.charAt(0).toUpperCase() + ctx.since.slice(1);
    const g = [];
    if (p.home != null || p.w != null || p.mo != null || p.opp != null || p.slot) {
      let s = `in ${p.home != null ? (p.home ? "home" : "road") + " games" : "games"}`;
      if (p.w != null) s += ` played on ${DOWN[p.w]}s`;
      if (p.mo != null) s += p.w != null ? ` in ${ctx.month(p.mo)}` : ` played in ${ctx.month(p.mo)}`;
      if (p.opp != null) s += ` against the ${ctx.team(p.opp)}`;
      if (p.slot) s += role === "B" ? ` while ${ORD[p.slot]}` : p.slot === 1 ? " as starters" : " coming off the bench";
      g.push(s);
    }
    return lead + (g.length ? ", " + g.join(" ") : "");
  }
  function shortLabel(sub, role, ctx) {
    const p = Object.fromEntries(sub), b = [];
    if (p.home != null) b.push(p.home ? "Home" : "Road");
    if (p.w != null) b.push(DSH[p.w]);
    if (p.mo != null) b.push(ctx.month(p.mo).includes("/") ? "Mar/Apr" : ctx.month(p.mo).slice(0, 3));
    if (p.opp != null) b.push("vs " + ctx.team(p.opp));
    if (p.slot) b.push(role === "B" ? ORDS[p.slot] : p.slot === 1 ? "As starter" : "Off bench");
    if (p.y != null) b.push(ctx.sl(p.y));
    if (p.sage != null) b.push("Age " + p.sage);
    if (p.first != null) b.push("First " + p.first + " G");
    return b.join(" · ") || "Career";
  }
  function describe(role, c, ctx) {
    const [s, kind, noun, short, den, min] = c.d;
    const a = show(role, c.d, c.va), b = show(role, c.d, c.vb), P = phrase(c.sub, role, ctx);
    let verb;
    const team = role[0] === "T" && role.length === 2, has = team ? "have" : "has", avg = team ? "average" : "averages";
    if (kind === "count") verb = `{A} ${has} more ${noun} than {B} (${a} to ${b})`;
    else if (kind === "pg") verb = `{A} ${avg} more ${noun} per game than {B} (${a} to ${b})`;
    else if (kind === "rate") verb = `{A} ${has} a higher ${noun} than {B} (${a} to ${b}, minimum ${min} ${denName(den)} each)`;
    else if (den === "G") verb = `{A} ${avg} fewer ${noun} per game than {B} (${a} to ${b}, minimum ${min} games each)`;
    else verb = `{A} ${has} a lower ${noun} than {B} (${a} to ${b}, minimum ${den === "OUT" ? min / 3 : min} ${denName(den)} each)`;
    const minTxt = kind === "rate" || (kind === "low" && den !== "G") ? `Minimum ${den === "OUT" && kind === "low" ? min / 3 : min} ${denName(den)} each`
      : kind === "low" ? `Minimum ${min} games each` : kind === "pg" ? "Per game" : "";
    const title = (kind === "pg" ? noun + " per game" : kind === "low" && den === "G" ? noun + " per game" : noun);
    return { text: `${P}, ${verb}.`, label: shortLabel(c.sub, role, ctx), stat: short, a, b, games: [c.ga, c.gb],
      title, phrase: P, min: minTxt, low: kind === "low" };
  }
  const denName = d => ({ PA: "plate appearances", AB: "at-bats", OUT: "innings", FGA: "field-goal attempts", "3PA": "three-point attempts", FTA: "free-throw attempts", ATT: "pass attempts", CAR: "carries", G: "games" }[d] || d);

  // A straightforward career comparison for the "standard" graphic
  function career(eng, role, a, b) {
    const SUM = root.Engine.ROLES[role].sum, TA = sum(eng.rows(role, a), SUM), TB = sum(eng.rows(role, b), SUM);
    let defs = { B: [["G", "count", "", "Games"], ["H", "count", "", "Hits"], ["HR", "count", "", "HR"], ["RBI", "count", "", "RBI"], ["AVG", "rate", "", "AVG"], ["OPS", "rate", "", "OPS"]],
      P: [["G", "count", "", "Games"], ["W", "count", "", "Wins"], ["SO", "count", "", "Strikeouts"], ["SV", "count", "", "Saves"], ["ERA", "low", "", "ERA"], ["WHIP", "low", "", "WHIP"]],
      N: [["G", "count", "", "Games"], ["PTS", "pg", "", "Points/G"], ["REB", "pg", "", "Rebounds/G"], ["AST", "pg", "", "Assists/G"], ["FGP", "rate", "", "FG%"], ["3PM", "count", "", "3-pointers"]],
      F: [["G", "count", "", "Games"], ["PYD", "count", "", "Pass Yds"], ["PTD", "count", "", "Pass TD"], ["INT", "count", "", "INT thrown"], ["RYD", "count", "", "Rush Yds"], ["RTD", "count", "", "Rush TD"],
          ["REC", "count", "", "Receptions"], ["REYD", "count", "", "Rec Yds"], ["RETD", "count", "", "Rec TD"], ["TKL", "count", "", "Tackles"], ["DSK2", "count", "", "Sacks"], ["DINT", "count", "", "INT"]],
      TM: [["G", "count", "", "Games"], ["W", "count", "", "Wins"], ["WPCT", "rate", "", "Win %"], ["R", "count", "", "Runs"], ["HR", "count", "", "HR"], ["ERA", "low", "", "ERA"]],
      TN: [["G", "count", "", "Games"], ["W", "count", "", "Wins"], ["WPCT", "rate", "", "Win %"], ["PTS", "pg", "", "Points/G"], ["PA", "low", "", "Opp Points/G", "G", 1], ["3PM", "count", "", "3-pointers"]],
      TF: [["G", "count", "", "Games"], ["W", "count", "", "Wins"], ["WPCT", "rate", "", "Win %"], ["PF", "pg", "", "Points/G"], ["PA", "low", "", "Opp Points/G", "G", 1], ["DSK2", "count", "", "Sacks"]] }[role];
    if (role === "F") defs = [defs[0], ...defs.slice(1).filter(d => total(role, TA, d[0]) + total(role, TB, d[0]) > 0)].slice(0, 6);
    return defs.map(d => {
      const va = d[0] === "G" ? TA.G : value(role, TA, d), vb = d[0] === "G" ? TB.G : value(role, TB, d);
      const low = d[1] === "low" || d[0] === "INT";
      return { label: d[3], a: d[0] === "G" ? va.toLocaleString("en-US") : show(role, d, va), b: d[0] === "G" ? vb.toLocaleString("en-US") : show(role, d, vb), win: va === vb ? 0 : (low ? va < vb : va > vb) ? 1 : 2 };
    });
  }

  root.StatWar = { war, career };
  if (typeof module !== "undefined") module.exports = root.StatWar;
})(typeof window !== "undefined" ? window : globalThis);
