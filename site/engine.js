// Query engine: aggregates game rows by a spec and tests stat conditions.
// One engine per league; roles: B (MLB hitters), P (MLB pitchers), N (NBA), F (NFL).
// Works in the browser and in Node (for testing against the Python generators).
(function (root) {
  const ROLES = {
    B: { off: 400, i16: [], u8: ["opp", "home", "slotx", "PA", "AB", "R", "H", "D2", "D3", "HR", "RBI", "BB", "SO", "SB", "HBP", "SF"],
         season: (y, m) => y, month: m => Math.max(4, m), ageRef: [6, 30] },
    P: { off: 400, i16: [], u8: ["opp", "home", "GS", "W", "L", "SV", "OUT", "TBF", "H", "R", "ER", "HR", "BB", "SO", "HBP"],
         season: (y, m) => y, month: m => Math.max(4, m), ageRef: [6, 30] },
    N: { off: 0, i16: [], u8: ["opp", "home", "slotx", "MIN", "PTS", "REB", "OREB", "AST", "STL", "BLK", "TOV", "PF", "FGM", "FGA", "3PM", "3PA", "FTM", "FTA"],
         season: (y, m) => (m >= 9 ? y + 1 : y), month: m => m, ageRef: null },
    F: { off: 0, i16: ["PYD", "RYD", "REYD"], u8: ["opp", "home", "slotx", "CMP", "ATT", "PTD", "INT", "SK", "CAR", "RTD", "REC", "TGT", "RETD", "TKL", "DSK2", "DINT", "PD", "FF", "FUM"],
         season: (y, m) => (m >= 8 ? y : y - 1), month: m => (m === 2 ? 1 : m), ageRef: [9, 1] },
    // franchise game logs (team mode)
    TM: { off: 0, i16: [], u8: ["opp", "home", "slotx", "R", "RA", "W", "L", "H", "D2", "D3", "HR", "BB", "SO", "SB", "PSO", "HA", "ER", "OUT"],
          season: (y, m) => y, month: m => Math.max(4, m), ageRef: null },
    TN: { off: 0, i16: [], u8: ["opp", "home", "slotx", "PTS", "PA", "W", "L", "REB", "OREB", "AST", "STL", "BLK", "TOV", "FGM", "FGA", "3PM", "3PA", "FTM", "FTA"],
          season: (y, m) => (m >= 9 ? y + 1 : y), month: m => m, ageRef: null },
    TF: { off: 0, i16: ["PYD", "RYD"], u8: ["opp", "home", "slotx", "PF", "PA", "W", "L", "PTD", "RTD", "INT", "SK", "DSK2", "DINT", "FUM"],
          season: (y, m) => (m >= 8 ? y : y - 1), month: m => (m === 2 ? 1 : m), ageRef: null },
  };
  const NOSUM = new Set(["opp", "home", "slotx"]);
  for (const k in ROLES) ROLES[k].sum = [...ROLES[k].i16, ...ROLES[k].u8].filter(c => !NOSUM.has(c) && !(k === "P" && false));

  function parse(buf, R) {
    const dv = new DataView(buf), n = dv.getUint32(0, true);
    let o = 4; const c = { n };
    c.pid = new Uint16Array(buf, o, n); o += 2 * n;
    c.day = new Uint16Array(buf, o, n); o += 2 * n;
    for (const k of R.i16) { c[k] = new Int16Array(buf, o, n); o += 2 * n; }
    for (const k of R.u8) { c[k] = new Uint8Array(buf, o, n); o += n; }
    return c;
  }

  // calendar lookups; index 0 = 400 days before 2000-01-01
  const ND = 10800, Y = new Uint16Array(ND), M = new Uint8Array(ND), D = new Uint8Array(ND), W = new Uint8Array(ND);
  for (let d = 0; d < ND; d++) {
    const t = new Date(Date.UTC(2000, 0, 1) + (d - 400) * 864e5);
    Y[d] = t.getUTCFullYear(); M[d] = t.getUTCMonth() + 1; D[d] = t.getUTCDate(); W[d] = (t.getUTCDay() + 6) % 7;
  }
  const MN = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const dayStr = d => `${MN[M[d] - 1]} ${D[d]}, ${Y[d]}`;

  // bufs: {role: ArrayBuffer}
  function Engine(bufs, meta) {
    this.data = {}; for (const r in bufs) this.data[r] = parse(bufs[r], ROLES[r]);
    this.meta = meta; this.players = meta.players;
    this.tidx = {}; meta.teams.forEach((t, i) => (this.tidx[t[0]] = i));
  }

  function ageAt(b, d) { if (!b) return NaN; let a = Y[d] - b[0]; if (M[d] < b[1] || (M[d] === b[1] && D[d] < b[2])) a--; return a; }
  function seasonAge(b, y, ref) { if (!b || !ref) return NaN; let a = y - b[0]; if (b[1] > ref[0] || (b[1] === ref[0] && b[2] > ref[1])) a--; return a; }

  function stat(role, t, s) {
    if (role === "B") {
      switch (s) {
        case "2B": return t.D2; case "3B": return t.D3;
        case "XBH": return t.D2 + t.D3 + t.HR;
        case "TB": return t.H + t.D2 + 2 * t.D3 + 3 * t.HR;
        case "AVG": return t.AB > 0 ? t.H / t.AB : 0;
        case "OBP": return (t.H + t.BB + t.HBP) / Math.max(1, t.AB + t.BB + t.HBP + t.SF);
        case "SLG": return t.AB > 0 ? (t.H + t.D2 + 2 * t.D3 + 3 * t.HR) / t.AB : 0;
        case "OPS": return stat(role, t, "OBP") + stat(role, t, "SLG");
      }
    } else if (role === "P") {
      switch (s) {
        case "IP": return t.OUT / 3;
        case "ERA": return t.OUT > 0 ? t.ER * 27 / t.OUT : 99;
        case "WHIP": return t.OUT > 0 ? (t.H + t.BB) * 3 / t.OUT : 99;
        case "K9": return t.OUT > 0 ? t.SO * 27 / t.OUT : 0;
      }
    } else if (role === "N") {
      switch (s) {
        case "MISS": return t.FGA - t.FGM;
        case "FGP": return t.FGA > 0 ? t.FGM / t.FGA : 0;
        case "3PP": return t["3PA"] > 0 ? t["3PM"] / t["3PA"] : 0;
        case "FTP": return t.FTA > 0 ? t.FTM / t.FTA : 0;
        case "PPG": return t.G ? t.PTS / t.G : 0;
        case "RPG": return t.G ? t.REB / t.G : 0;
        case "APG": return t.G ? t.AST / t.G : 0;
      }
    } else if (role === "TM") {
      switch (s) {
        case "2B": return t.D2; case "3B": return t.D3;
        case "DIFF": return t.R - t.RA; case "WPCT": return t.G ? t.W / t.G : 0;
        case "ERA": return t.OUT > 0 ? t.ER * 27 / t.OUT : 99;
      }
    } else if (role === "TN") {
      switch (s) {
        case "DIFF": return t.PTS - t.PA; case "WPCT": return t.G ? t.W / t.G : 0;
        case "PPG": return t.G ? t.PTS / t.G : 0; case "FGP": return t.FGA > 0 ? t.FGM / t.FGA : 0;
        case "3PP": return t["3PA"] > 0 ? t["3PM"] / t["3PA"] : 0;
      }
    } else if (role === "TF") {
      switch (s) {
        case "DIFF": return t.PF - t.PA; case "WPCT": return t.G ? t.W / t.G : 0;
        case "PPG": return t.G ? t.PF / t.G : 0; case "DSK": return t.DSK2 / 2;
      }
    } else if (role === "F") {
      switch (s) {
        case "SCRY": return t.RYD + t.REYD;
        case "TD": return t.RTD + t.RETD;
        case "CMPP": return t.ATT > 0 ? t.CMP / t.ATT : 0;
        case "YPC": return t.CAR > 0 ? t.RYD / t.CAR : 0;
        case "DSK": return t.DSK2 / 2;
      }
    }
    return t[s];
  }
  function test(role, t, c) {
    const x = stat(role, t, c[0]);
    return c[1] === ">=" ? x >= c[2] - 1e-9 : x <= c[2] + 1e-9;
  }

  // exact "first N at-bats / plate appearances" for MLB hitters: one byte per plate appearance,
  // in the same order as the hitter game rows (see pipeline/mlb_pa.py)
  Engine.prototype.setPA = function (buf) {
    const n = new DataView(buf).getUint32(0, true), pas = new Uint8Array(buf, 4, n), c = this.data.B;
    const start = new Int32Array(c.n + 1);
    for (let i = 0; i < c.n; i++) start[i + 1] = start[i] + c.PA[i];
    if (start[c.n] !== n) return false;
    this.pas = pas; this.paStart = start; return true;
  };
  Engine.prototype.run = function (spec) {
    const role = spec.role, R = ROLES[role], c = this.data[role], P = this.players, off = R.off;
    const SUM = R.sum, cols = SUM.map(k => c[k]);
    const opp = spec.opp != null && spec.opp !== "" ? this.tidx[spec.opp] : -1;
    const home = spec.home != null && spec.home !== "" ? +spec.home : -1;
    const month = spec.month ? +spec.month : 0, dow = spec.dow != null && spec.dow !== "" ? +spec.dow : -1;
    const slot = spec.slot ? +spec.slot : 0, gs = !!+(spec.gs || 0);
    const from = spec.from || 0, to = spec.to || 9999;
    const agelt = spec.agelt ? +spec.agelt : 0, sagele = spec.sagele ? +spec.sagele : 0, sagege = spec.sagege ? +spec.sagege : 0;
    const win = spec.window, N = +spec.N || 0, pers = !!spec.perseason;
    const newOnly = (win === "first" && !pers) || agelt > 0;
    const unit = role === "B" && win === "first" && (spec.unit === "AB" || spec.unit === "PA") && this.pas ? spec.unit : null;
    const pas = this.pas, pst = this.paStart;
    const conds = spec.conds || [];
    const acc = new Map(), games = [];
    for (let i = 0, n = c.n; i < n; i++) {
      const d = c.day[i] + off, y = R.season(Y[d], M[d]);
      if (y < from || y > to) continue;
      if (opp >= 0 && c.opp[i] !== opp) continue;
      if (home >= 0 && c.home[i] !== home) continue;
      if (month && R.month(M[d]) !== month) continue;
      if (dow >= 0 && W[d] !== dow) continue;
      if (slot && ((c.slotx[i] & 15) !== slot || !(c.slotx[i] & 16))) continue;
      if (gs && !c.GS[i]) continue;
      const p = c.pid[i], pl = P[p];
      if (newOnly && !(pl.d >= 2000)) continue;
      if (agelt && !(ageAt(pl.b, d) < agelt)) continue;
      if (sagele && !(seasonAge(pl.b, y, R.ageRef) <= sagele)) continue;
      if (sagege && !(seasonAge(pl.b, y, R.ageRef) >= sagege)) continue;
      if (win === "game") {
        const t = { p, G: 1, day: d, opp: c.opp[i], season: y };
        for (let k = 0; k < SUM.length; k++) t[SUM[k]] = cols[k][i];
        games.push(t); continue;
      }
      const key = (win === "season" || pers) ? p * 128 + (y - 1990) : p;
      let a = acc.get(key);
      if (!a) { a = { p, G: 0, y0: y, y1: y, season: (win === "season" || pers) ? y : 0, done: false }; for (const k of SUM) a[k] = 0; acc.set(key, a); }
      if (a.done) continue;
      if (unit) {   // step through this game's plate appearances until the Nth at-bat / plate appearance
        let used = 0;
        for (let k = pst[i], e = pst[i + 1]; k < e && !a.done; k++) {
          const b = pas[k], code = b & 15; used++;
          a.PA++; a.RBI += b >> 4;
          const isAB = code <= 5;
          if (isAB) a.AB++;
          if (code >= 2 && code <= 5) { a.H++; if (code === 3) a.D2++; else if (code === 4) a.D3++; else if (code === 5) a.HR++; }
          else if (code === 1) a.SO++;
          else if (code === 6 || code === 12) a.BB++;
          else if (code === 7) a.HBP++;
          else if (code === 8) a.SF++;
          if ((unit === "PA" ? a.PA : a.AB) === N) a.done = true;
        }
        if (used) { a.G++; a.y1 = y; a.day = d; }
        continue;
      }
      for (let k = 0; k < SUM.length; k++) a[SUM[k]] += cols[k][i];
      a.G++; a.y1 = y; a.day = d;
      if (win === "first" && a.G === N) a.done = true;
    }
    let rows = win === "game" ? games : [...acc.values()];
    if (win === "first") rows = rows.filter(r => r.done);
    if (unit) for (const r of rows) { r.R = NaN; r.SB = NaN; }   // not attributable to individual plate appearances
    const total = rows.length;
    for (const r of rows) { let m = 0; for (const cd of conds) if (test(role, r, cd)) m++; r.met = m; }
    const key0 = conds[0] ? conds[0] : ["G", ">=", 0];
    const dir = key0[1] === "<=" ? 1 : -1;
    const k1 = conds[1];
    const cmp = (a, b) => {
      let x = stat(role, a, key0[0]) - stat(role, b, key0[0]);
      if (x) return dir * x;
      if (k1) { x = stat(role, a, k1[0]) - stat(role, b, k1[0]); if (x) return (k1[1] === "<=" ? 1 : -1) * x; }
      return 0;
    };
    const hits = rows.filter(r => r.met === conds.length).sort(cmp);
    const near = conds.length ? rows.filter(r => r.met < conds.length).sort((a, b) => (b.met - a.met) || cmp(a, b)).slice(0, 10) : [];
    return { role, total, hits, near };
  };


  // ---- per-player game logs (for Stat War) ----
  Engine.prototype.index = function (role) {
    this._idx = this._idx || {};
    if (this._idx[role]) return this._idx[role];
    const c = this.data[role], n = c.n, np = this.players.length;
    const start = new Int32Array(np + 1);
    for (let i = 0; i < n; i++) start[c.pid[i] + 1]++;
    for (let p = 0; p < np; p++) start[p + 1] += start[p];
    const pos = start.slice(0, np), list = new Int32Array(n);
    for (let i = 0; i < n; i++) list[pos[c.pid[i]]++] = i;
    return (this._idx[role] = { start, list });
  };
  // one object per game for player p, in date order
  Engine.prototype.rows = function (role, p) {
    const { start, list } = this.index(role), R = ROLES[role], c = this.data[role], pl = this.players[p], out = [];
    for (let k = start[p]; k < start[p + 1]; k++) {
      const i = list[k], d = c.day[i] + R.off, y = R.season(Y[d], M[d]);
      const r = { d, y, mo: R.month(M[d]), w: W[d], opp: c.opp[i], home: c.home[i],
        slot: c.slotx && (c.slotx[i] & 16) ? (c.slotx[i] & 15) : 0, gs: c.GS ? c.GS[i] : 0,
        sage: seasonAge(pl.b, y, R.ageRef), G: 1 };
      for (const s of R.sum) r[s] = c[s][i];
      out.push(r);
    }
    return out;
  };

  Engine.stat = stat; Engine.dayStr = dayStr; Engine.ROLES = ROLES;
  root.Engine = Engine;
  if (typeof module !== "undefined") module.exports = Engine;
})(typeof window !== "undefined" ? window : globalThis);
