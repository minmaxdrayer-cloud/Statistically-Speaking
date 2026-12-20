// Broadcast-style stat graphics drawn on canvas, in three sizes:
// wide 1600x900 (16:9), square 1080x1080 (Instagram post), story 1080x1920 (Instagram/TikTok story).
(function (root) {
  const FMT = { wide: [1600, 900], square: [1080, 1080], story: [1080, 1920] };
  const GOLD = "#f2c14e", URL = "STATISTICALLYSPEAKINGSPORTS.COM";
  const CF = (w, px) => `${w} ${Math.round(px)}px "Barlow Condensed", Oswald, "Arial Narrow", sans-serif`;
  let logoP = null;
  const logo = () => logoP || (logoP = new Promise(r => { const i = new Image(); i.onload = () => r(i); i.onerror = () => r(null); i.src = "img/logo-512.png"; }));
  async function fonts() {
    try { await Promise.all(["700 80px 'Barlow Condensed'", "600 60px 'Barlow Condensed'", "500 40px 'Barlow Condensed'"].map(f => document.fonts.load(f))); } catch (e) {}
  }
  function rr(ctx, x, y, w, h, r) {
    ctx.beginPath(); ctx.moveTo(x + r, y); ctx.arcTo(x + w, y, x + w, y + h, r); ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r); ctx.arcTo(x, y, x + w, y, r); ctx.closePath();
  }
  function fit(ctx, text, maxW, w, start, min) {
    let px = start; ctx.font = CF(w, px);
    while (ctx.measureText(text).width > maxW && px > min) { px -= 1; ctx.font = CF(w, px); }
    return px;
  }
  function wrap(ctx, text, maxW) {
    const words = String(text).split(/\s+/), lines = []; let line = "";
    for (const w of words) { const t = line ? line + " " + w : w; if (ctx.measureText(t).width > maxW && line) { lines.push(line); line = w; } else line = t; }
    if (line) lines.push(line); return lines;
  }
  // biggest font (start..min) at which text wraps into the box
  function block(ctx, text, maxW, maxH, w, start, min, lh) {
    let px = start, lines;
    for (; px >= min; px -= 2) { ctx.font = CF(w, px); lines = wrap(ctx, text, maxW); if (lines.length * px * lh <= maxH) break; }
    return { px: Math.max(px, min), lines };
  }

  function backdrop(ctx, W, H, c) {
    let g = ctx.createLinearGradient(0, 0, 0, H);
    g.addColorStop(0, "#2c2f35"); g.addColorStop(0.55, "#16181b"); g.addColorStop(1, "#08090a");
    ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
    const R = Math.max(W, H);
    g = ctx.createRadialGradient(W / 2, -H * 0.12, 10, W / 2, -H * 0.12, R * 0.75);
    g.addColorStop(0, "rgba(196,22,48,.55)"); g.addColorStop(1, "rgba(196,22,48,0)");
    ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
    g = ctx.createRadialGradient(0, H, 10, 0, H, R * 0.6); g.addColorStop(0, c.band + "88"); g.addColorStop(1, c.band + "00");
    ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
    g = ctx.createRadialGradient(W, H, 10, W, H, R * 0.6); g.addColorStop(0, c.band + "66"); g.addColorStop(1, c.band + "00");
    ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
    // metallic light streaks
    const lean = H * 0.5;
    for (const [x0, wd, a] of [[-0.15, 0.10, 0.05], [0.10, 0.025, 0.08], [0.48, 0.14, 0.035], [0.78, 0.035, 0.07], [0.9, 0.09, 0.04]]) {
      const x = x0 * W, w = wd * W;
      const sg = ctx.createLinearGradient(x, H, x + lean, 0);
      sg.addColorStop(0, "rgba(255,255,255,0)"); sg.addColorStop(0.5, `rgba(255,255,255,${a})`); sg.addColorStop(1, "rgba(255,255,255,0)");
      ctx.fillStyle = sg; ctx.beginPath(); ctx.moveTo(x + lean, 0); ctx.lineTo(x + lean + w, 0); ctx.lineTo(x + w, H); ctx.lineTo(x, H); ctx.fill();
    }
  }
  function panel(ctx, x, y, w, h, s) {
    ctx.save(); ctx.shadowColor = "rgba(0,0,0,.6)"; ctx.shadowBlur = 40 * s; ctx.shadowOffsetY = 12 * s;
    rr(ctx, x, y, w, h, 12 * s);
    const g = ctx.createLinearGradient(0, y, 0, y + h); g.addColorStop(0, "#272a30"); g.addColorStop(1, "#121417");
    ctx.fillStyle = g; ctx.fill(); ctx.restore();
    rr(ctx, x, y, w, h, 12 * s); ctx.lineWidth = 2.5 * s; ctx.strokeStyle = "rgba(255,255,255,.42)"; ctx.stroke();
    rr(ctx, x + 6 * s, y + 6 * s, w - 12 * s, h - 12 * s, 9 * s); ctx.lineWidth = 1; ctx.strokeStyle = "rgba(255,255,255,.08)"; ctx.stroke();
  }
  function header(ctx, x, y, w, title, sub, s) {
    ctx.textAlign = "left"; ctx.textBaseline = "alphabetic"; ctx.fillStyle = "#fff";
    const T = title.toUpperCase(), px = fit(ctx, T, w, 700, 56 * s, 30 * s);
    ctx.fillText(T, x, y + px * 0.9); let yy = y + px * 0.9;
    if (sub) {
      ctx.fillStyle = "rgba(255,255,255,.72)"; ctx.font = CF(600, 30 * s);
      let lines = wrap(ctx, sub.toUpperCase(), w);
      if (lines.length > 2) { lines = lines.slice(0, 2); lines[1] = lines[1].replace(/\s+\S+$/, "") + "…"; }
      lines.forEach(l => { yy += 34 * s; ctx.fillText(l, x, yy); });
    }
    yy += 18 * s; ctx.fillStyle = "rgba(255,255,255,.16)"; ctx.fillRect(x, yy, w, 2 * s);
    return yy + 2 * s;
  }
  function pill(ctx, cx, cy, text, s) {
    const T = text.toUpperCase(); ctx.font = CF(700, 27 * s);
    const tw = Math.min(ctx.measureText(T).width, 900 * s), w = tw + 60 * s, h = 48 * s;
    ctx.save(); ctx.shadowColor = "rgba(0,0,0,.5)"; ctx.shadowBlur = 14 * s;
    rr(ctx, cx - w / 2, cy - h / 2, w, h, h / 2);
    const g = ctx.createLinearGradient(0, cy - h / 2, 0, cy + h / 2); g.addColorStop(0, "#e3263d"); g.addColorStop(1, "#9b0e20");
    ctx.fillStyle = g; ctx.fill(); ctx.restore();
    rr(ctx, cx - w / 2, cy - h / 2, w, h, h / 2); ctx.strokeStyle = "rgba(255,255,255,.35)"; ctx.lineWidth = 1.5 * s; ctx.stroke();
    ctx.fillStyle = "#fff"; ctx.textAlign = "center"; ctx.textBaseline = "middle"; fit(ctx, T, 900 * s, 700, 27 * s, 16 * s);
    ctx.fillText(T, cx, cy + 1 * s); ctx.textAlign = "left"; ctx.textBaseline = "alphabetic";
  }
  async function chrome(ctx, f, W, H, s, c) {
    const L = await logo();
    const tag = `${c.league} · ${c.since}`.toUpperCase();
    if (f === "story") {
      if (L) ctx.drawImage(L, W / 2 - 150, 90, 300, 300);
      ctx.fillStyle = "rgba(255,255,255,.75)"; ctx.font = CF(600, 34); ctx.textAlign = "center"; ctx.fillText(tag, W / 2, 440);
      ctx.fillStyle = "rgba(255,255,255,.55)"; ctx.font = CF(600, 30); ctx.fillText(URL, W / 2, H - 70);
    } else {
      const ls = f === "wide" ? 104 : 112;
      if (L) ctx.drawImage(L, 36 * s, 22 * s, ls, ls);
      ctx.textAlign = "left"; ctx.fillStyle = "rgba(255,255,255,.85)"; ctx.font = CF(700, 30 * s);
      ctx.fillText(tag, 36 * s + ls + 18, 22 * s + ls / 2 + 10 * s);
      ctx.textAlign = "right"; ctx.fillStyle = "rgba(255,255,255,.5)"; ctx.font = CF(600, 24 * s);
      ctx.fillText(URL, W - 40 * s, H - 26 * s);
    }
    ctx.textAlign = "left";
  }
  function frame(f, W, H) {      // panel rectangle for each size
    if (f === "wide") return [110, 150, W - 220, 650];
    if (f === "square") return [48, 170, W - 96, 800];
    return [56, 500, W - 112, 1150];
  }

  // ---- single stat: {name, meta, text, context, pill}
  async function stat(ctx, f, W, H, s, c, d) {
    const [x, y, w, h] = frame(f, W, H), pad = 44 * s;
    panel(ctx, x, y, w, h, s);
    let top = header(ctx, x + pad, y + pad * 0.8, w - 2 * pad, d.name, d.meta, s);
    const bottom = y + h - (d.context ? 90 : 56) * s;
    const b = block(ctx, d.text, w - 2 * pad, bottom - top - 30 * s, 600, f === "story" ? 76 : 62 * s, 26 * s, 1.18);
    ctx.fillStyle = "#fff"; ctx.font = CF(600, b.px);
    const startY = top + 26 * s + (bottom - top - 30 * s - b.lines.length * b.px * 1.18) / 2;
    b.lines.forEach((l, i) => ctx.fillText(l, x + pad, startY + b.px * (i + 0.92) * 1.18));
    if (d.context) { ctx.fillStyle = GOLD; ctx.font = CF(700, 30 * s); ctx.fillText(d.context.toUpperCase(), x + pad, y + h - 48 * s); }
    pill(ctx, x + w / 2, y + h, d.pill, s);
  }

  // ---- one category, two players: {title, sub, stat, rows:[{name, val, games, win}], pill}
  async function duel(ctx, f, W, H, s, c, d) {
    const [x, y, w, h] = frame(f, W, H), pad = 44 * s;
    panel(ctx, x, y, w, h, s);
    let top = header(ctx, x + pad, y + pad * 0.8, w - 2 * pad, d.title, d.sub, s);
    const cName = x + pad, cVal = x + w - pad - (f === "wide" ? 300 : 260) * s, cG = x + w - pad;
    ctx.fillStyle = GOLD; ctx.font = CF(700, 28 * s); ctx.textAlign = "left"; ctx.fillText("PLAYER", cName, top + 52 * s);
    ctx.textAlign = "center"; ctx.fillText(d.stat.toUpperCase(), cVal, top + 52 * s);
    ctx.textAlign = "right"; ctx.fillText("GAMES", cG, top + 52 * s);
    const avail = y + h - 50 * s - (top + 70 * s), rh = Math.min(avail / 2, (f === "story" ? 300 : 180) * s);
    d.rows.forEach((r, i) => {
      const ry = top + 70 * s + i * rh, mid = ry + rh / 2;
      if (i) { ctx.fillStyle = "rgba(255,255,255,.12)"; ctx.fillRect(x + pad, ry, w - 2 * pad, 2 * s); }
      ctx.textBaseline = "middle"; ctx.textAlign = "left"; ctx.fillStyle = r.win ? "#fff" : "rgba(255,255,255,.72)";
      fit(ctx, r.name, cVal - cName - 140 * s, 700, Math.min(rh * 0.42, 74 * s), 30 * s); ctx.fillText(r.name, cName, mid);
      ctx.textAlign = "center"; ctx.font = CF(700, Math.min(rh * 0.55, 110 * s)); ctx.fillText(r.val, cVal, mid + 2 * s);
      ctx.textAlign = "right"; ctx.fillStyle = "rgba(255,255,255,.75)"; ctx.font = CF(600, Math.min(rh * 0.3, 46 * s)); ctx.fillText(String(r.games), cG, mid);
      if (r.win) { ctx.fillStyle = GOLD; ctx.beginPath(); ctx.moveTo(cName - 26 * s, mid - 12 * s); ctx.lineTo(cName - 12 * s, mid); ctx.lineTo(cName - 26 * s, mid + 12 * s); ctx.fill(); }
    });
    ctx.textBaseline = "alphabetic"; ctx.textAlign = "left";
    pill(ctx, x + w / 2, y + h, d.pill, s);
  }

  // ---- side-by-side comparison: {title, sub, a:{name, sub}, b:{name, sub}, rows:[{label, a, b}], pill}
  async function compare(ctx, f, W, H, s, c, d) {
    let [x, y, w, h] = frame(f, W, H);
    if (f === "wide") {   // monogram tiles either side, panel in the middle like a broadcast comparison
      x = 330; w = W - 660;
      const tile = (tx, p) => {
        const g = ctx.createLinearGradient(tx, 0, tx + 230, 0); g.addColorStop(0, c.band); g.addColorStop(1, c.deep);
        rr(ctx, tx, 250, 230, 420, 14); ctx.fillStyle = g; ctx.fill(); ctx.strokeStyle = "rgba(255,255,255,.3)"; ctx.lineWidth = 2; ctx.stroke();
        const ini = p.name.split(/\s+/).filter(Boolean).map(t => t[0]).join("").slice(0, 3).toUpperCase();
        ctx.fillStyle = "rgba(255,255,255,.92)"; ctx.textAlign = "center"; ctx.textBaseline = "middle"; fit(ctx, ini, 200, 700, 150, 60); ctx.fillText(ini, tx + 115, 430);
        ctx.font = CF(600, 24); ctx.fillStyle = "rgba(255,255,255,.8)"; const sub = (p.sub || "").toUpperCase(); fit(ctx, sub, 210, 600, 24, 14); ctx.fillText(sub, tx + 115, 620);
        ctx.textAlign = "left"; ctx.textBaseline = "alphabetic";
      };
      tile(70, d.a); tile(W - 300, d.b);
    }
    const pad = 40 * s;
    panel(ctx, x, y, w, h, s);
    ctx.textAlign = "center";
    let top = y + pad * 0.8;
    ctx.fillStyle = "#fff"; const T = d.title.toUpperCase(); const tp = fit(ctx, T, w - 2 * pad, 700, 54 * s, 28 * s);
    ctx.fillText(T, x + w / 2, top + tp * 0.9); top += tp * 0.9;
    if (d.sub) { ctx.fillStyle = "rgba(255,255,255,.72)"; fit(ctx, d.sub.toUpperCase(), w - 2 * pad, 600, 28 * s, 16 * s); top += 36 * s; ctx.fillText(d.sub.toUpperCase(), x + w / 2, top); }
    top += 22 * s; ctx.fillStyle = "rgba(255,255,255,.16)"; ctx.fillRect(x + pad, top, w - 2 * pad, 2 * s);
    const cA = x + w * 0.2, cL = x + w * 0.5, cB = x + w * 0.8, colW = w * 0.34;
    // names
    ctx.fillStyle = GOLD; const nameY = top + 56 * s;
    const short = n => { const p = n.split(/\s+/); return p.length > 1 && f === "wide" ? p.slice(1).join(" ") : n; };
    for (const [cx, p] of [[cA, d.a], [cB, d.b]]) { const N = short(p.name).toUpperCase(); fit(ctx, N, colW, 700, 44 * s, 22 * s); ctx.fillText(N, cx, nameY); }
    if (f !== "wide") { ctx.fillStyle = "rgba(255,255,255,.6)"; ctx.font = CF(600, 22 * s);
      for (const [cx, p] of [[cA, d.a], [cB, d.b]]) { const S = (p.sub || "").toUpperCase(); fit(ctx, S, colW, 600, 22 * s, 14 * s); ctx.fillText(S, cx, nameY + 30 * s); } }
    const r0 = nameY + (f === "wide" ? 26 : 56) * s, rows = d.rows.slice(0, 6);
    const rh = Math.min((y + h - 46 * s - r0) / rows.length, (f === "story" ? 170 : 110) * s);
    rows.forEach((r, i) => {
      const mid = r0 + i * rh + rh / 2;
      if (i) { ctx.fillStyle = "rgba(255,255,255,.10)"; ctx.fillRect(x + pad, r0 + i * rh, w - 2 * pad, 1.5 * s); }
      ctx.textBaseline = "middle";
      ctx.fillStyle = GOLD; fit(ctx, r.label, w * 0.38, 700, Math.min(rh * 0.34, 38 * s), 14 * s); ctx.fillText(r.label, cL, mid);
      ctx.fillStyle = "#fff"; const vp = Math.min(rh * 0.5, 64 * s);
      fit(ctx, r.a, colW, 700, vp, 18 * s); ctx.fillText(r.a, cA, mid + 2 * s);
      fit(ctx, r.b, colW, 700, vp, 18 * s); ctx.fillText(r.b, cB, mid + 2 * s);
    });
    ctx.textBaseline = "alphabetic"; ctx.textAlign = "left";
    pill(ctx, x + w / 2, y + h, d.pill, s);
  }

  // ---- several stats for one player: {title, sub, items:[{text, ctx}], pill}
  async function list(ctx, f, W, H, s, c, d) {
    const [x, y, w, h] = frame(f, W, H), pad = 44 * s;
    panel(ctx, x, y, w, h, s);
    const top = header(ctx, x + pad, y + pad * 0.8, w - 2 * pad, d.title, d.sub, s) + 14 * s;
    const items = d.items.slice(0, 6), rh = (y + h - 46 * s - top) / items.length;
    const nb = Math.min(rh * 0.62, 62 * s), tx = x + pad + nb + 26 * s, tw = x + w - pad - tx;
    items.forEach((it, i) => {
      const ry = top + i * rh;
      if (i) { ctx.fillStyle = "rgba(255,255,255,.10)"; ctx.fillRect(x + pad, ry, w - 2 * pad, 1.5 * s); }
      // gold number tile
      rr(ctx, x + pad, ry + (rh - nb) / 2, nb, nb, 6 * s); ctx.fillStyle = GOLD; ctx.fill();
      ctx.fillStyle = "#16181b"; ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.font = CF(700, nb * 0.6);
      ctx.fillText(String(i + 1), x + pad + nb / 2, ry + rh / 2 + 2 * s);
      ctx.textAlign = "left"; ctx.textBaseline = "alphabetic";
      const ctxH = it.ctx ? Math.min(26 * s, rh * 0.18) : 0;
      const b = block(ctx, it.text, tw, rh - ctxH - 22 * s, 600, Math.min((f === "story" ? 64 : 46) * s, rh * 0.34), 16 * s, 1.15);
      const total = b.lines.length * b.px * 1.15 + (ctxH ? ctxH + 8 * s : 0);
      let ty = ry + (rh - total) / 2;
      ctx.fillStyle = "#fff"; ctx.font = CF(600, b.px);
      b.lines.forEach((l, k) => ctx.fillText(l, tx, ty + b.px * (k + 0.9) * 1.15));
      if (ctxH) { ctx.fillStyle = GOLD; ctx.font = CF(700, ctxH); ctx.fillText(it.ctx.toUpperCase(), tx, ty + b.lines.length * b.px * 1.15 + ctxH + 4 * s); }
    });
    pill(ctx, x + w / 2, y + h, d.pill, s);
  }

  async function render(cv, f, type, c, d) {
    await fonts();
    const [W, H] = FMT[f], s = f === "wide" ? 1 : f === "square" ? 0.95 : 1.32;
    cv.width = W; cv.height = H; const ctx = cv.getContext("2d");
    backdrop(ctx, W, H, c);
    await chrome(ctx, f, W, H, f === "story" ? 1 : s, c);
    await ({ stat, duel, compare, list })[type](ctx, f, W, H, s, c, d);
  }
  root.Gfx = { render, FMT };
})(window);
