// Emails the Stat of the Day to everyone who asked for it. Run by the nightly workflow after the site deploys.
// Picks exactly the stat the site shows today (same date, same formula), using the files in site/.
// Needs SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY and RESEND_API_KEY; without them it explains and exits quietly.
// Usage: node pipeline/send_sotd.js [--dry-run out.html] [--date YYYY-M-D]
const fs = require("fs"), zlib = require("zlib"), path = require("path");
const SITE = process.env.SITE_DIR || "site", HOST = "https://statisticallyspeakingsports.com/";
const FROM = process.env.SOTD_FROM || "Statistically Speaking <stats@statisticallyspeakingsports.com>";
const arg = k => { const i = process.argv.indexOf(k); return i > 0 ? process.argv[i + 1] : null; };
const DRY = process.argv.includes("--dry-run");

const read = f => JSON.parse(zlib.gunzipSync(Buffer.from(fs.readFileSync(path.join(SITE, f), "utf8"), "base64")).toString());
const LG = {mlb: ["MLB", "players.txt", "mlb_teams_meta.txt"], nba: ["NBA", "nba_players.txt", "nba_teams_meta.txt"], nfl: ["NFL", "nfl_players.txt", "nfl_teams_meta.txt"]};
// the same helpers as site/index.html
const hash = str => { let h = 2166136261; for (const ch of str) { h ^= ch.charCodeAt(0); h = Math.imul(h, 16777619); } return h >>> 0; };
const useless = sp => (sp.dow != null && sp.dow !== "") || !!sp.month || +sp.slot === 2 || (sp.window === "first" && !!sp.opp) || (sp.home != null && sp.home !== "");
const slug = x => String(x).toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
const hkey = t => hash(t).toString(36);
const b64u = x => Buffer.from(x, "utf8").toString("base64url");
const esc = s => String(s).replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));

// today's date on the West Coast (the email goes out before sunrise everywhere in the US)
const pt = new Intl.DateTimeFormat("en-US", {timeZone: "America/Los_Angeles", year: "numeric", month: "numeric", day: "numeric"}).formatToParts(new Date());
const part = t => +pt.find(x => x.type === t).value;
const key = arg("--date") || `${part("year")}-${part("month")}-${part("day")}`;
const [Y, M, D] = key.split("-").map(Number), when = new Date(Date.UTC(Y, M - 1, D, 12));
const longDate = when.toLocaleDateString("en-US", {weekday: "long", month: "long", day: "numeric", year: "numeric", timeZone: "UTC"});

function pick() {
  const lg = ["mlb", "nba", "nfl"][hash(key) % 3], m = read(LG[lg][1]);
  try { const tm = read(LG[lg][2]); if (tm.offset === m.players.length) m.players.push(...tm.teams); } catch (e) {}
  const pool = [];
  m.players.forEach((p, i) => p.s.forEach((x, k) => { if (useless(x[3])) pool.push([i, k]); }));
  if (!pool.length) throw new Error("no stat of the day available");
  const [i, k] = pool[hash(key + "|sotd") % pool.length], p = m.players[i], x = p.s[k];
  return {lg, p, x, rec: `${HOST}#${lg}/p/${encodeURIComponent(p.id)}/${slug(p.n)}/s/${hkey(x[0])}`, list: `${HOST}#${lg}/q/${b64u(JSON.stringify(x[3]))}`};
}

function email(s, unsub) {
  const name = LG[s.lg][0], sub = [s.p.t, s.p.pos].filter(Boolean).join(" · ");
  const html = `<!doctype html><html><body style="margin:0;background:#eef1ec;padding:24px 12px;font-family:Helvetica,Arial,sans-serif;color:#0c1a11">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr><td align="center">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:560px;background:#ffffff;border-radius:6px;overflow:hidden">
<tr><td style="background:#071f12;padding:16px 22px"><img src="${HOST}img/logo-96.png" width="34" height="34" alt="" style="vertical-align:middle;border-radius:50%"> <span style="color:#fff;font-size:19px;font-weight:bold;vertical-align:middle">Statistically <span style="color:#ffc914">Speaking</span></span></td></tr>
<tr><td style="padding:24px 22px 6px"><div style="display:inline-block;background:#ffc914;color:#0c1a11;font-size:12px;font-weight:bold;letter-spacing:1px;padding:4px 8px">STAT OF THE DAY · ${esc(name)}</div>
<p style="margin:10px 0 0;color:#56665b;font-size:14px">${esc(longDate)}</p></td></tr>
<tr><td style="padding:10px 22px 4px"><p style="margin:0;font-size:22px;font-weight:bold">${esc(s.p.n)}</p>${sub ? `<p style="margin:2px 0 0;color:#56665b;font-size:14px">${esc(sub)}</p>` : ""}
<p style="margin:14px 0 0;font-size:20px;line-height:1.4;border-left:5px solid #ffc914;padding-left:14px">${esc(s.x[0])}.</p>
${s.x[1] ? `<p style="margin:10px 0 0;color:#56665b;font-size:14px;padding-left:19px">${esc(s.x[1])}</p>` : ""}</td></tr>
<tr><td style="padding:20px 22px 8px"><a href="${s.list}" style="display:inline-block;background:#0e4a2a;color:#fff;text-decoration:none;font-weight:bold;padding:11px 16px;border-radius:4px;margin:0 8px 8px 0">See the list</a><a href="${s.rec}" style="display:inline-block;border:1px solid #c9d2cb;color:#0c1a11;text-decoration:none;font-weight:bold;padding:10px 16px;border-radius:4px;margin:0 0 8px">View the record</a></td></tr>
<tr><td style="padding:8px 22px 22px;border-top:1px solid #e3e8e4"><p style="margin:12px 0 0;font-size:15px">Today's <a href="${HOST}#real-or-fake" style="color:#0c1a11;font-weight:bold">Real or Fake?</a> has been published. Two statistics are accurate. One has been fabricated.</p></td></tr>
</table>
<p style="max-width:560px;margin:14px auto 0;color:#6b776f;font-size:12px;line-height:1.5">You are receiving this because you asked for the Stat of the Day when you created a Statistically Speaking account. <a href="${HOST}#unsubscribe/${unsub}" style="color:#6b776f">Unsubscribe</a></p>
</td></tr></table></body></html>`;
  const text = `STAT OF THE DAY · ${name} · ${longDate}\n\n${s.p.n}${sub ? " (" + sub + ")" : ""}\n${s.x[0]}.\n${s.x[1] ? s.x[1] + "\n" : ""}\nSee the list: ${s.list}\nView the record: ${s.rec}\n\nToday's Real or Fake? has been published: ${HOST}#real-or-fake\n\nUnsubscribe: ${HOST}#unsubscribe/${unsub}\n`;
  return {subject: `Stat of the Day: ${s.p.n}`, html, text};
}

async function main() {
  const s = pick();
  console.log(`${key}: ${LG[s.lg][0]} · ${s.p.n} · ${s.x[0]}`);
  if (DRY) { const e = email(s, "00000000-0000-0000-0000-000000000000"); const out = arg("--dry-run") || "sotd-email.html"; fs.writeFileSync(out, e.html); console.log("subject:", e.subject, "\nwrote", out); return; }
  const {SUPABASE_URL: U, SUPABASE_SERVICE_ROLE_KEY: K, RESEND_API_KEY: R} = process.env;
  if (!U || !K || !R) { console.log("Email is not set up yet (SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY or RESEND_API_KEY missing). Nothing sent."); return; }
  const db = (p, o = {}) => fetch(U.trim().replace(/\/+$/, "").replace(/\/rest\/v1$/, "") + "/rest/v1/" + p, Object.assign({}, o, {headers: Object.assign({apikey: K, Authorization: "Bearer " + K, "Content-Type": "application/json"}, o.headers || {})}));
  // claim today's send; a second run the same day stops here
  const claim = await db("email_log", {method: "POST", headers: {Prefer: "return=minimal"}, body: JSON.stringify({day: key})});
  if (claim.status === 409) { console.log("Already sent for", key); return; }
  if (!claim.ok) throw new Error("email_log: " + claim.status + " " + await claim.text());
  const rr = await db("rpc/sotd_recipients", {method: "POST", body: "{}"});
  if (!rr.ok) throw new Error("sotd_recipients: " + rr.status + " " + await rr.text());
  const people = await rr.json();
  let sent = 0, failed = 0;
  for (let i = 0; i < people.length; i += 100) {
    const batch = people.slice(i, i + 100).map(r => { const e = email(s, r.unsub_token);
      return {from: FROM, to: [r.email], subject: e.subject, html: e.html, text: e.text, headers: {"List-Unsubscribe": `<${HOST}#unsubscribe/${r.unsub_token}>`}}; });
    const res = await fetch("https://api.resend.com/emails/batch", {method: "POST", headers: {Authorization: "Bearer " + R, "Content-Type": "application/json"}, body: JSON.stringify(batch)});
    if (res.ok) sent += batch.length; else { failed += batch.length; console.log("Resend error", res.status, (await res.text()).slice(0, 300)); }
  }
  await db("email_log?day=eq." + encodeURIComponent(key), {method: "PATCH", headers: {Prefer: "return=minimal"}, body: JSON.stringify({sent})});
  console.log(`Sent ${sent} of ${people.length}${failed ? `; ${failed} failed` : ""}.`);
  if (failed && !sent) process.exit(1);
}
main().catch(e => { console.error(e.message || e); process.exit(1); });
