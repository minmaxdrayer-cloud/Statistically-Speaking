// Broadcast-style stat graphics, drawn on a 1600x900 canvas.
(function (root) {
  const W = 1600, H = 900, GOLD = "#ffc914", INK = "#0c1a11";
  const F = (w, px, fam) => `${w} ${px}px ${fam === "i" ? "Inter, system-ui, sans-serif" : "Oswald, Impact, 'Arial Narrow', sans-serif"}`;
  async function fonts() {
    try { await Promise.all(["700 80px Oswald", "500 60px Oswald", "600 28px Inter", "400 24px Inter"].map(f => document.fonts.load(f))); } catch (e) {}
  }
  function wrap(ctx, text, maxW) {
    const words = String(text).split(/\s+/), lines = []; let line = "";
    for (const w of words) { const t = line ? line + " " + w : w; if (ctx.measureText(t).width > maxW && line) { lines.push(line); line = w; } else line = t; }
    if (line) lines.push(line); return lines;
  }
  function fit(ctx, text, maxW, w, start, min, fam) {   // shrink font until text fits on one line
    let px = start; ctx.font = F(w, px, fam);
    while (ctx.measureText(text).width > maxW && px > min) { px -= 2; ctx.font = F(w, px, fam); }
    return px;
  }
  function backdrop(ctx, c) {
    ctx.fillStyle = c.band; ctx.fillRect(0, 0, W, H);
    const g = ctx.createLinearGradient(0, 0, W, H); g.addColorStop(0, "rgba(255,255,255,.10)"); g.addColorStop(1, "rgba(0,0,0,.35)");
    ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
    ctx.save(); ctx.globalAlpha = 0.06; ctx.fillStyle = "#fff";
    for (let x = -H; x < W; x += 90) { ctx.beginPath(); ctx.moveTo(x, H); ctx.lineTo(x + 40, H); ctx.lineTo(x + 40 + H * 0.6, 0); ctx.lineTo(x + H * 0.6, 0); ctx.fill(); }
    ctx.restore();
    // top strip
    ctx.fillStyle = c.deep; ctx.fillRect(0, 0, W, 78);
    ctx.fillStyle = GOLD; ctx.font = F(700, 30); ctx.textBaseline = "middle"; ctx.textAlign = "left";
    ctx.fillText("STATISTICALLY SPEAKING", 56, 40);
    ctx.fillStyle = "#fff"; ctx.textAlign = "right"; ctx.font = F(500, 28);
    ctx.fillText(c.league + "  ·  " + c.since.toUpperCase(), W - 56, 40);
    // bottom ticker
    ctx.fillStyle = c.deep; ctx.fillRect(0, H - 64, W, 64);
    ctx.fillStyle = GOLD; ctx.fillRect(0, H - 64, 14, 64);
    ctx.fillStyle = "rgba(255,255,255,.85)"; ctx.textAlign = "left"; ctx.font = F(400, 22, "i");
    ctx.fillText(c.footer, 44, H - 32);
    ctx.textAlign = "left"; ctx.textBaseline = "alphabetic";
  }

  // single-player stat: {name, team, text, sub}
  async function stat(cv, c, s) {
    await fonts(); cv.width = W; cv.height = H; const ctx = cv.getContext("2d");
    backdrop(ctx, c);
    // tag + name bar
    const tag = c.since.toUpperCase();
    ctx.font = F(700, 34); const tw = ctx.measureText(tag).width + 48;
    ctx.fillStyle = GOLD; ctx.fillRect(80, 170, tw, 70);
    ctx.fillStyle = INK; ctx.textBaseline = "middle"; ctx.fillText(tag, 104, 206);
    const nm = s.name.toUpperCase(); const px = fit(ctx, nm, W - 160 - tw - 60, 700, 54, 30);
    const nw = Math.min(W - 160 - tw, ctx.measureText(nm).width + 60);
    ctx.fillStyle = c.deep; ctx.fillRect(80 + tw, 170, nw, 70);
    ctx.fillStyle = "#fff"; ctx.font = F(700, px); ctx.fillText(nm, 80 + tw + 30, 207);
    // main panel
    let size = 64, lines;
    do { ctx.font = F(500, size); lines = wrap(ctx, s.text, W - 160 - 90); size -= 4; } while (lines.length * size * 1.22 > 380 && size > 34);
    size += 4; const lh = size * 1.2, ph = lines.length * lh + 70;
    ctx.fillStyle = "#fff"; ctx.fillRect(80, 240, W - 160, ph);
    ctx.fillStyle = GOLD; ctx.fillRect(80, 240, 18, ph);
    ctx.fillStyle = INK; ctx.textBaseline = "top"; ctx.font = F(500, size);
    lines.forEach((l, i) => ctx.fillText(l, 135, 240 + 36 + i * lh));
    if (s.sub) {
      ctx.fillStyle = "#e7ebe5"; ctx.fillRect(80, 240 + ph, W - 160, 64); ctx.fillStyle = GOLD; ctx.fillRect(80, 240 + ph, 18, 64);
      ctx.fillStyle = "#33443a"; ctx.font = F(600, 26, "i"); ctx.textBaseline = "middle"; ctx.fillText(s.sub, 135, 240 + ph + 33);
    }
    if (s.team) { ctx.fillStyle = "rgba(255,255,255,.85)"; ctx.font = F(500, 30); ctx.textBaseline = "alphabetic"; ctx.fillText(s.team.toUpperCase(), 84, 150); }
  }

  // comparison: {title, subtitle, a:{name, sub}, b:{name, sub}, rows:[{label, a, b, win}]}
  async function compare(cv, c, s) {
    await fonts(); cv.width = W; cv.height = H; const ctx = cv.getContext("2d");
    backdrop(ctx, c);
    ctx.textAlign = "center"; ctx.textBaseline = "alphabetic"; ctx.fillStyle = "#fff";
    ctx.font = F(700, 58); ctx.fillText(s.title.toUpperCase(), W / 2, 160);
    ctx.fillStyle = "rgba(255,255,255,.8)"; ctx.font = F(400, 26, "i"); ctx.fillText(s.subtitle, W / 2, 200);
    // name plates
    const plate = (x, align, p, win) => {
      ctx.fillStyle = win ? GOLD : c.deep; ctx.fillRect(x, 228, 560, 96);
      ctx.fillStyle = win ? INK : "#fff"; ctx.textAlign = "center"; ctx.textBaseline = "middle";
      const px = fit(ctx, p.name.toUpperCase(), 520, 700, 44, 26); ctx.fillText(p.name.toUpperCase(), x + 280, 264);
      ctx.font = F(600, 20, "i"); ctx.fillText((p.sub || "").toUpperCase(), x + 280, 302);
    };
    const aw = s.rows.filter(r => r.win === 1).length, bw = s.rows.filter(r => r.win === 2).length;
    plate(80, "left", s.a, aw > bw); plate(W - 640, "right", s.b, bw > aw);
    ctx.fillStyle = "#fff"; ctx.font = F(700, 40); ctx.textAlign = "center"; ctx.fillText("VS", W / 2, 278);
    // rows
    const rows = s.rows.slice(0, 6), top = 350, rh = Math.min(78, (H - 64 - 30 - top) / rows.length);
    rows.forEach((r, i) => {
      const y = top + i * rh;
      ctx.fillStyle = i % 2 ? "rgba(255,255,255,.92)" : "#fff"; ctx.fillRect(80, y, W - 160, rh - 8);
      // label
      ctx.fillStyle = c.deep; ctx.fillRect(W / 2 - 300, y, 600, rh - 8);
      ctx.fillStyle = "#fff"; ctx.textAlign = "center"; ctx.textBaseline = "middle";
      fit(ctx, r.label, 570, 600, 26, 15, "i"); ctx.fillText(r.label, W / 2, y + (rh - 8) / 2);
      // values
      const val = (x, v, win) => {
        if (win) { ctx.fillStyle = GOLD; ctx.fillRect(x - 150, y + 8, 300, rh - 24); }
        ctx.fillStyle = INK; ctx.font = F(700, Math.min(46, rh * 0.6)); ctx.fillText(v, x, y + (rh - 8) / 2 + 2);
      };
      val(80 + (W / 2 - 300 - 80) / 2, r.a, r.win === 1);
      val(W - 80 - (W / 2 - 300 - 80) / 2, r.b, r.win === 2);
    });
    ctx.textAlign = "left";
  }
  root.Gfx = { stat, compare };
})(window);
