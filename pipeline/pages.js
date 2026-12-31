// Builds one plain, indexable page per player and team (site/<league>/<name>/index.html), a page listing
// everyone in each league, the "latest distinctions" pages, and sitemap.xml. Search engines cannot see the
// interactive site's #-links, so these pages are how players' distinctions get found in search.
// Run after the data files are built: node pipeline/pages.js
const fs = require("fs"), zlib = require("zlib"), path = require("path");
const SITE = process.env.SITE_DIR || "site", HOST = "https://statisticallyspeakingsports.com/";
const read = f => JSON.parse(zlib.gunzipSync(Buffer.from(fs.readFileSync(path.join(SITE, f), "utf8"), "base64")).toString());
const LG = {
  mlb: {name: "MLB", file: "players.txt", teams: "mlb_teams_meta.txt", since: "2000", deep: "#071f12", band: "#0e4a2a"},
  nba: {name: "NBA", file: "nba_players.txt", teams: "nba_teams_meta.txt", since: "2001-02", deep: "#2b1206", band: "#8f3510"},
  nfl: {name: "NFL", file: "nfl_players.txt", teams: "nfl_teams_meta.txt", since: "1999", deep: "#160e08", band: "#3b2a1d"}};
// the same helpers as site/index.html, so links open the same record
const hash = str => { let h = 2166136261; for (const ch of str) { h ^= ch.charCodeAt(0); h = Math.imul(h, 16777619); } return h >>> 0; };
const slug = x => String(x).toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
const hkey = t => hash(t).toString(36);
const b64u = x => Buffer.from(x, "utf8").toString("base64url");
const esc = s => String(s).replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
const app = (lg, p, x) => `/#${lg}/p/${encodeURIComponent(p.id)}/${slug(p.n)}${x ? `/s/${hkey(x[0])}` : ""}`;
const query = (lg, x) => `/#${lg}/q/${b64u(JSON.stringify(x[3]))}`;
const yrs = (lg, p) => !p.y ? "" : lg === "nba" ? `${p.y[0] - 1}-${String(p.y[0]).slice(2)} to ${p.y[1] - 1}-${String(p.y[1]).slice(2)}` : p.y[0] === p.y[1] ? `${p.y[0]}` : `${p.y[0]}–${p.y[1]}`;

const GTAG = `<script async src="https://www.googletagmanager.com/gtm.js?id=GTM-KCZ2963K"></script>
<script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments);}gtag('js',new Date());</script>`;
function shell(lg, {title, desc, canon, body, crumbs}) {
  const c = LG[lg];
  return `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
${GTAG}
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>${esc(title)}</title>
<meta name="description" content="${esc(desc)}">
<link rel="canonical" href="${canon}">
<meta property="og:type" content="website"><meta property="og:site_name" content="Statistically Speaking">
<meta property="og:title" content="${esc(title)}"><meta property="og:description" content="${esc(desc)}">
<meta property="og:url" content="${canon}"><meta property="og:image" content="${HOST}img/og.png">
<meta name="twitter:card" content="summary_large_image"><meta name="twitter:image" content="${HOST}img/og.png">
<link rel="icon" href="/favicon.ico" sizes="any"><link rel="apple-touch-icon" href="/img/apple-touch-icon.png">
<style>
:root{--bg:#f3f5f1;--card:#fff;--ink:#0c1a11;--mute:#56665b;--line:#d6ddd7;--gold:#ffc914;--band:${c.band};--deep:${c.deep}}
@media(prefers-color-scheme:dark){:root{--bg:#0d0f0e;--card:#161a18;--ink:#e8eee9;--mute:#9aab9f;--line:#28302b}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.55 Inter,system-ui,-apple-system,"Segoe UI",sans-serif}
a{color:inherit}
header{background:var(--deep);border-bottom:4px solid var(--gold)}
header .in{max-width:1000px;margin:0 auto;padding:12px 20px;display:flex;align-items:center;gap:14px;flex-wrap:wrap}
header .brand{display:flex;align-items:center;gap:10px;color:#fff;text-decoration:none;font:700 21px Oswald,"Barlow Condensed","Arial Narrow",sans-serif}
header .brand b{color:var(--gold)}
header nav{margin-left:auto;display:flex;gap:16px;font-size:15px}
header nav a{color:rgba(255,255,255,.8);text-decoration:none}
main{max-width:1000px;margin:0 auto;padding:22px 20px 60px}
.crumbs{font-size:14px;color:var(--mute);margin:0 0 10px}
h1{font:700 clamp(34px,6vw,54px)/1.05 Oswald,"Barlow Condensed","Arial Narrow",sans-serif;margin:0}
.sub{color:var(--mute);margin:6px 0 18px}
.cta{display:inline-block;background:var(--gold);color:#0c1a11;font-weight:700;text-decoration:none;padding:11px 18px;border-radius:4px;margin:0 0 22px}
h2{font:700 26px Oswald,"Barlow Condensed","Arial Narrow",sans-serif;margin:30px 0 4px}
.lede{color:var(--mute);margin:0 0 12px}
ol.d{list-style:none;margin:0;padding:0;display:grid;gap:10px}
ol.d li{background:var(--card);border:1px solid var(--line);border-left:6px solid var(--band);border-radius:4px;padding:12px 16px}
ol.d.bad li{border-left-color:#c8362b}
ol.d .t{font-size:19px;font-weight:500;line-height:1.25}
ol.d .k{display:flex;flex-wrap:wrap;gap:6px 16px;justify-content:space-between;color:var(--mute);font-size:14px;margin-top:6px}
ol.d .who{font:700 18px Oswald,"Barlow Condensed",sans-serif}
.idx{columns:3 220px;column-gap:28px;padding:0;list-style:none;margin:8px 0}
.idx li{break-inside:avoid;padding:2px 0}
.idx small{color:var(--mute)}
.letters{display:flex;flex-wrap:wrap;gap:6px 10px;margin:10px 0 0;font-weight:700}
.rel{columns:3 200px;column-gap:24px;padding:0;list-style:none}
footer{max-width:1000px;margin:0 auto;padding:0 20px 40px;color:var(--mute);font-size:13px}
</style>
</head>
<body>
<header><div class="in"><a class="brand" href="/"><img src="/img/logo-96.png" alt="" width="36" height="36">Statistically <b>Speaking</b></a>
<nav><a href="/mlb/">MLB</a><a href="/nba/">NBA</a><a href="/nfl/">NFL</a></nav></div></header>
<main>
${crumbs ? `<p class="crumbs">${crumbs}</p>` : ""}
${body}
</main>
<footer>Statistically Speaking indexes every regular-season game on file for statistical distinction. Each distinction is checked against every player in the database: “only player” means only player. MLB data: Retrosheet. NFL data: nflverse. <a href="/privacy.html">Privacy policy</a></footer>
</body>
</html>
`;
}

const urls = [];
function write(rel, html, pri) {
  const f = path.join(SITE, rel, "index.html");
  fs.mkdirSync(path.dirname(f), {recursive: true}); fs.writeFileSync(f, html);
  urls.push([HOST + rel + (rel ? "/" : ""), pri]);
}
function item(lg, p, x, withName) {
  return `<li>${withName ? `<div class="who"><a href="/${lg}/${p._slug}/">${esc(p.n)}</a></div>` : ""}<div class="t">${esc(x[0])}${/\d$/.test(x[0]) ? "" : "."}</div><div class="k"><span>${esc(x[1] || "")}</span><span><a href="${app(lg, p, x)}">View in the record book</a> · <a href="${query(lg, x)}">See the list</a></span></div></li>`;
}

for (const lg of Object.keys(LG)) {
  const c = LG[lg], m = read(c.file);
  let teams = [];
  try { const tm = read(c.teams); if (tm.offset === m.players.length) teams = tm.teams; } catch (e) {}
  const people = m.players.filter(p => p.s.length), all = [...people, ...teams.filter(t => t.s.length)];
  // stable, readable addresses; a shared name gets the player's id added
  const seen = {};
  for (const p of all) { const b = slug(p.n) || "player"; seen[b] = (seen[b] || 0) + 1; }
  for (const p of all) { const b = slug(p.n) || "player"; p._slug = seen[b] > 1 ? `${b}-${slug(p.id)}` : b; }
  const byTeam = {};
  for (const p of people) if (p.t) (byTeam[p.t] = byTeam[p.t] || []).push(p);
  for (const p of all) {
    const good = p.s.filter(x => !x[2]), bad = p.s.filter(x => x[2]), isTeam = !!p.team;
    const meta = isTeam ? `${c.name} team · ${yrs(lg, p)}` : [p.t, p.pos, yrs(lg, p), p.g ? `${p.g.toLocaleString("en-US")} ${lg === "mlb" ? "" : "games"}`.trim() : ""].filter(Boolean).join(" · ");
    const n = good.length;
    const title = `${p.n}: ${n} statistical distinction${n === 1 ? "" : "s"} (${c.name}) | Statistically Speaking`;
    const desc = good.length ? `${good[0][0]}. ${n > 1 ? `Plus ${n - 1} more oddly specific distinction${n > 2 ? "s" : ""} on file for ${p.n}.` : ""}`.trim() : `Cautionary notes on file for ${p.n}.`;
    const rel = (byTeam[p.t] || []).filter(q => q !== p && !isTeam).sort((a, b) => b.s.length - a.s.length).slice(0, 12);
    const body = `<h1>${esc(p.n)}</h1>
<p class="sub">${esc(meta)}</p>
<a class="cta" href="${app(lg, p)}">Open in the interactive record book</a>
${good.length ? `<h2>Distinctions</h2><p class="lede">Performances no other ${isTeam ? "team" : "player"} on file has matched (${c.name}, since ${c.since}).</p><ol class="d">${good.map(x => item(lg, p, x)).join("")}</ol>` : ""}
${bad.length ? `<h2>Cautionary notes</h2><p class="lede">Distinctions of a less flattering nature.</p><ol class="d bad">${bad.map(x => item(lg, p, x)).join("")}</ol>` : ""}
${rel.length ? `<h2>Also on file: ${esc(p.t)}</h2><ul class="rel">${rel.map(q => `<li><a href="/${lg}/${q._slug}/">${esc(q.n)}</a></li>`).join("")}</ul>` : ""}`;
    write(`${lg}/${p._slug}`, shell(lg, {title, desc, canon: `${HOST}${lg}/${p._slug}/`, body,
      crumbs: `<a href="/">Statistically Speaking</a> › <a href="/${lg}/">${c.name}</a> › ${esc(p.n)}`}), isTeam ? 0.7 : Math.min(0.8, 0.4 + good.length / 50));
  }
  // league index: every player and team with something on file, A to Z by last name
  const last = p => p.n.split(" ").slice(-1)[0].replace(/^(Jr\.|Sr\.|II|III|IV)$/, "") || p.n;
  const sorted = [...people].sort((a, b) => (last(a) + a.n).localeCompare(last(b) + b.n));
  const groups = {};
  for (const p of sorted) { const L0 = (last(p)[0] || "#").toUpperCase(); (groups[/[A-Z]/.test(L0) ? L0 : "#"] = groups[/[A-Z]/.test(L0) ? L0 : "#"] || []).push(p); }
  const R = m.recent && m.recent.items ? m.recent.items.filter(([i, k]) => m.players[i] && m.players[i].s[k]) : [];
  const body = `<h1>${c.name} statistical distinctions</h1>
<p class="sub">${people.length.toLocaleString("en-US")} players and ${teams.length} teams with distinctions on file, indexed from every regular-season game since ${c.since}.</p>
<a class="cta" href="/#${lg}">Search the ${c.name} record book</a>
${R.length ? `<h2>Latest distinctions</h2><p class="lede">Entered into the record from the most recent games.</p><ol class="d">${R.slice(0, 10).map(([i, k]) => item(lg, m.players[i], m.players[i].s[k], true)).join("")}</ol>` : ""}
${teams.length ? `<h2>Teams</h2><ul class="idx">${teams.filter(t => t.s.length).sort((a, b) => a.n.localeCompare(b.n)).map(t => `<li><a href="/${lg}/${t._slug}/">${esc(t.n)}</a></li>`).join("")}</ul>` : ""}
<h2>Players</h2><p class="letters">${Object.keys(groups).map(k => `<a href="#${k}">${k}</a>`).join(" ")}</p>
${Object.entries(groups).map(([k, ps]) => `<h3 id="${k}">${k}</h3><ul class="idx">${ps.map(p => `<li><a href="/${lg}/${p._slug}/">${esc(p.n)}</a> <small>${esc(p.t || "")}</small></li>`).join("")}</ul>`).join("\n")}`;
  write(lg, shell(lg, {title: `${c.name} Statistical Distinctions: Every Player | Statistically Speaking`,
    desc: `Oddly specific ${c.name} statistics for ${people.length.toLocaleString("en-US")} players and every team: the narrow splits where each one stands alone.`, canon: `${HOST}${lg}/`, body,
    crumbs: `<a href="/">Statistically Speaking</a> › ${c.name}`}), 0.9);
  console.log(lg, all.length, "pages");
}
const today = new Date().toISOString().slice(0, 10);
const xml = `<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url><loc>${HOST}</loc><lastmod>${today}</lastmod><changefreq>daily</changefreq><priority>1.0</priority></url>
${urls.map(([u, p]) => `  <url><loc>${u}</loc><lastmod>${today}</lastmod><priority>${p.toFixed(1)}</priority></url>`).join("\n")}
  <url><loc>${HOST}privacy.html</loc><changefreq>yearly</changefreq><priority>0.1</priority></url>
</urlset>
`;
fs.writeFileSync(path.join(SITE, "sitemap.xml"), xml);
console.log("sitemap", urls.length + 2, "addresses");
