# Statistically Speaking

A deadpan record book of oddly specific MLB, NBA and NFL distinctions — the "only player since 19XX to…" kind.

- **Player distinctions:** search a player for the narrow splits where he stands alone.
- **Stat War:** pick a player to be proven better and one to be proven worse; every split of their records is reviewed and the supporting evidence presented.
- **Query the record book:** define any split and threshold and list every qualifying player.
- **Graphics:** broadcast-style PNGs of any stat, plus head-to-head and career comparison cards.
- **Stat of the Day:** one completely useless stat, every day.
- **Real or Fake?:** a daily game. Three statistics, one fabricated (a record raised just past the truth); identify the fabrication.
- **At-bat and plate-appearance windows (MLB hitters):** “first N” queries can count at-bats or plate appearances instead of games, from `site/pa.txt` (one byte per plate appearance, built by `pipeline/mlb_pa.py`).
- **Latest distinctions:** a collapsed bar below the player section listing the distinctions earned in the most recent night of NBA games (or week of NFL games). Built by `pipeline/nbanfl_gen.py` into each league's `recent` list; every one is re-checked by `check.js`.
- **Player pages for search engines:** `pipeline/pages.js` writes a plain page for every player and team with distinctions (`/nba/stephen-curry/`), a page per league listing them all, and `sitemap.xml`. Built at deploy time, not committed.
- **Tonight's Notes:** a pregame packet of player and team distinctions for every NBA and NFL game on today's schedule.
- **Team mode:** franchise distinctions, team-vs-team Stat War, and teams in the query tool.
- **Shareable links:** every player, distinction, Stat War, query, Tonight's Notes and Real or Fake? has its own address.

The site lives in `site/` and is served by GitHub Pages. It updates itself:

| Job | When | What it does |
|---|---|---|
| **Nightly update (NBA + NFL)** | Every night, 3:17 a.m. Pacific (and after any change you push) | Downloads the latest NBA and NFL box scores, regenerates every stat, checks the site's search against them, and redeploys. If anything fails, the site keeps the previous day's version. |
| **MLB new-season check** | 1st of each month | Retrosheet releases each MLB season once, after it ends. When a new one appears this rebuilds the MLB stats, saves them here, and redeploys. Otherwise it leaves a tiny "keep-alive" commit so GitHub never pauses the nightly job. |

## One-time setup

1. Create a **public** repository (GitHub Pages is free for public repositories).
2. **Settings → Pages → Build and deployment → Source: GitHub Actions.**
3. Upload everything in this folder, including the hidden `.github` folder (on a Mac, press
   Cmd + Shift + . in Finder to show it).
4. Open the **Actions** tab. The *Nightly update* job starts by itself after the upload; when it turns green
   (about 5 minutes) the site is live at `https://minmaxdrayer-cloud.github.io/Statistically-Speaking/`.

## If something breaks

- A red ✗ in the Actions tab means that night's update failed; the site simply keeps the last good version.
  The usual cause is a data source changing its format. Re-run it from the Actions tab, or ask Claude to fix the scripts.
- To force an MLB rebuild: Actions → *MLB new-season check* → Run workflow → tick "Rebuild MLB".

## How it works

- `pipeline/mlb.sh` — Retrosheet play-by-play → per-player game lines (Chadwick's `cwdaily`, source in `chadwick/`)
  → `mlb_gen.py` finds every split where a player stands alone → `mlb_render.py` writes the sentences →
  `mlb_export.py` packs the data for the page.
- `pipeline/nbanfl.sh` — same idea for the NBA (`nbanfl_prep.py`, `nbanfl_gen.py nba`) and NFL (`… nfl`), plus team files (`team_gen.py`) and the upcoming schedule (`schedule.py`).
- `site/engine.js` — the in-browser search engine; `pipeline/check.js` makes sure it agrees with the generator.

## Data credits

- **MLB:** The information used here was obtained free of charge from and is copyrighted by Retrosheet.
  Interested parties may contact Retrosheet at www.retrosheet.org. Mirrored by the Chadwick Baseball Bureau;
  Chadwick tools are GPL-2.0 (see `chadwick/LICENSE`).
- **NBA:** ESPN box scores via the sportsdataverse (hoopR) data releases.
- **NFL:** nflverse player stats, schedules and player data.

## Accounts and the Stat of the Day email (optional)

Accounts keep a visitor's Real or Fake? record across devices and sign them up for a daily Stat of the Day email.
Everything is off until it is configured; the site works the same without it.

- `supabase/setup.sql` — run once in the Supabase SQL editor (accounts table, security rules, unsubscribe, delete-account).
- `site/index.html` — set `SB_URL` and `SB_KEY` (the project URL and public anon key) to turn on the Sign in button.
- `pipeline/send_sotd.js` — run by the nightly workflow after deploying; sends the day's stat through Resend, at most once a day.
  Needs repository secrets `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` and `RESEND_API_KEY`.
  Preview without sending: `node pipeline/send_sotd.js --dry-run email.html`.
- `site/privacy.html` — privacy policy linked from the sign-up form and the footer.
