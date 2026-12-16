# CLAUDE.md — Quigley Discovery

Context for Claude Code working on this repo. Read this first.

> **Which data is actually available from Spotify / YouTube (and what's
> blocked) is documented in [`DATA_SOURCES.md`](DATA_SOURCES.md).** Read it
> before proposing or building any stats feature — e.g. Spotify followers /
> popularity are NOT available on this tier; YouTube views/subs ARE.

## What this is

A weekly independent-music discovery site. Each week features 5 independent
artists. The defining feature: artist stats are **real and live** — pulled from
the Spotify and YouTube APIs — and the trend badge is a genuine week-over-week
change, not a placeholder.

Grew out of a design mockup (a single exported `.dc.html` file). That mockup is
gone; its design values were ported into `frontend/styles.css`. The original
fake "+X%" (a hash of the artist's name) was the thing this rebuild replaced
with real data.

## Stack & why

- **Vanilla HTML/CSS/JS front end** — deliberately no framework/build step so
  the project is trivial to run and hand off (one ecosystem: Python).
- **FastAPI + SQLite/Postgres back end** — the backend exists for one reason: API keys
  can't live in a public page, and the trend % needs stored history. Running
  locally, keys sit in `.env` and never reach the browser.

## Architecture

```
Browser ──GET /api/artists──> FastAPI ──> SQLite (latest + previous snapshot)
Browser ──POST /api/refresh─> FastAPI ──> refresh.py ──> Spotify + YouTube APIs
                                                   └──> writes a snapshot row
```

- Trend % = `(latest - week_ago) / week_ago`, computed in
  `db.get_artists_for_week()` by comparing the latest snapshot with the most
  recent snapshot at least 6 days older (`TREND_MIN_GAP`). The homepage badge
  uses YouTube views.
- A snapshot is one row per artist per refresh. No trend appears until there
  is a snapshot ~a week older than the latest one; refreshing more often is
  fine (it always compares against ~a week back).
- Refresh runs **only on the server's own clock**: `app._refresh_timer`
  takes a snapshot when the newest one is 4+ hours old (checked every 15
  min while the server is up; Render's free server sleeps when idle, so
  quiet nights have fewer points). No outside cron, by choice. Visits and
  page loads NEVER call YouTube/Instagram/Spotify: live calls are only
  allowed inside `usage.scheduled()`, everything else serves saved copies,
  so traffic can't spend API allowance. Deployment notes are in README.

## Files

- **Drops are on Tuesdays** (since the week of Dec 8, 2026; before that,
  Mondays). Stored `week_of` keys were NOT migrated: weeks up to 2026-12-07
  are keyed by their Monday, so never show a raw key. Show the drop date:
  `db.drop_date()` / play.js `QDPlay.dropLabel()` / app.js `weekLabel()` /
  archive.html (all = the Tuesday on or after the key). New weeks: set
  `CURRENT_WEEK` to the Tuesday (e.g. "2026-12-15"). Q Dollars weeks open
  Tuesday 00:00 and lock at the end of Monday, Pacific (`play.week_start` /
  `lock_at`); weeks before `play.TUESDAY_WEEKS_FROM` keep the Monday open and
  Sunday lock they were played with.
- `backend/seed.py` — the artist roster + week metadata. **This is the file you
  edit to publish a new week.** Push it: on startup `db.init_db()` syncs seed.py
  into the DB (insert new slugs, update existing ones, never touch earlier
  weeks). `python -m backend.db --publish` runs the same sync locally. Artist slugs are UNIQUE
  across all weeks, so each week's artists need new slugs.
- `backend/db.py` — schema, seed sync, trend query, subscribers. No ORM.
  Uses Postgres (`DATABASE_URL`, free Neon, so history survives Render
  redeploys) only on the host (`RENDER` set) or with `USE_LIVE_DB=1`; locally it
  is always the `data.db` SQLite file, so drafts can't reach the live DB.
  `python -m backend.db --pull-live` copies the live artists, snapshots and
  saved API responses down (read-only, no API calls). Queries are
  written SQLite-style (`?`, `:name`); `_PgConn` translates them. Keep new SQL
  portable to both (e.g. `ON CONFLICT`, not `INSERT OR IGNORE`).
- `backend/history.py` + `frontend/profile-data.js` — profile "Explore the
  Data" charts via `GET /api/artist/{slug}/history`: every YouTube upload
  (publish date + current views; Topic channels fall back to search), Spotify
  release dates, and stored snapshots. YouTube gives no past view counts, so
  only the snapshot line is true growth over time.
- `frontend/reels-phone.js` — the scrollable phone that IS each homepage
  artist card: the first screen introduces the artist (app.js `phoneIntro`:
  featured tag or genre, name sized to fit, 2 profile photos, numbers + See
  the data, Full profile), then scroll down into 5 music reels per artist, hand-picked in seed.py `MUSIC_REELS`
  (about the music, and checked to play on other sites; Instagram blocks
  embedding reels that use licensed music). Only one reel plays at a time.
  `GET /api/artist/{slug}/top-reels`, saved data only. **Add 5 for each new
  week's artists** (else they get their top 5 by views; fewer than 5 picks are filled with their most-viewed reels that have a video). A pick with no saved
  video gives its spot to their most-viewed reel that has one. Profiles no longer
  show a reel box (removed Dec 2026, the owner didn't like it): the top has a
  flat Spotify player under the text, and the background video is the music
  video; profile-hero.js falls back to the silent reel (`data-reel-src`) when
  an artist has no music video.
- `frontend/bg-video.js` — an artist's YouTube music video behind any
  section marked `data-bg-video` (homepage About + signup, Q Dollars, portfolio
  and archive tops) and behind each profile's top (profile-hero.js, which falls
  back to the silent Instagram reel when an artist has no video): a still
  thumbnail that turns into the video on its own, muted, while on screen
  (paused when scrolled away); "Click for sound" (or a click on the
  background) turns sound on, and any other sound on the page (reel, Spotify,
  record player) mutes it again. Credited bottom right. Other pages: a different artist per section, shuffled
  per visit (`data-bg-video="<slug>"` pins one). Videos: seed.py `BG_VIDEOS`
  (hand-picked ids, first one on the profile), else the artist's most-viewed
  uploads titled as a music video from the last 18 months.
  `GET /api/bg-videos[?artist=<slug>]`, saved data only.
- `frontend/bill.js` — the Q dollar bill: a simple black-and-white,
  hand-drawn-looking play bill per artist each week (name in their font, big
  Q, "In Independents We Trust", Q$1 corner) in a spinning stack you can flip
  through. **Parked (Dec 2026): on no page**, the owner didn't like it yet.
  To bring back: `<div class="qbills" id="q-bills"></div>`, `bill.js`, and
  `QDBill.mountWeek(...)` on q-dollars.html (CSS is in styles.css).
- `frontend/record.js` + `backend/previews.py` — the record player on each
  profile (replaces the flat Spotify box): drag a song onto the turntable (or
  tap it) to play its 30-second preview with the cover on the spinning vinyl.
  Songs + previews from Apple's free iTunes Search API (no key), fetched only
  in the scheduled refresh (daily for this week's artists), saved in api_cache;
  `GET /api/artist/{slug}/tracks`. Full Apple catalog via seed.py
  `APPLE_MUSIC_IDS` (**add one for each new artist**; Apple's name search
  only returns a slice), ranked by the YouTube views of the matching saved
  upload, then newest. Hand-pick songs in seed.py `SONG_PICKS` (add / drop by
  title). Fewer than 3 songs: Spotify box stays.
- `frontend/one-player.js` — one sound at a time on profiles: starting the
  reel, Spotify, YouTube or the record player stops the others (iframes are
  noticed by focus; YouTube paused via enablejsapi, Instagram/Spotify
  reloaded; record.js joins via `qd:sound-start` / `qd:stop-sounds`).
  New profile pages need this script.
- `frontend/covers.js` — moving album covers: the homepage hero wall and the
  small strip atop each profile (`GET /api/covers`, saved Spotify data).
  Wall covers open the artist's profile; profile strip covers open Spotify.
- `frontend/q-dollars.html` — the Q Dollars page (menu "Q Dollars"): first
  "Free weekly game, not real money." and 3 numbered steps (no background
  video here, on purpose), then the Artist Market board (`home-play.js`, `GET /api/market` = `play.market()`):
  each artist as a stock: their name big, ticker small under/next to it
  (seed.py `TICKERS`; add one per new artist), a price that opened at $1.00Q Tuesday and moves with the same
  boosted growth as picks, today's/week's change, a sparkline per snapshot,
  and the QD Index (average of five). "Players this week" shows only at 5+.
  Then the leaderboard, the all-time market (`frontend/alltime.js`,
  `GET /api/market/all-time` = `play.all_time()`: every artist ever featured
  as a stock from $1.00Q on their own drop day, same 20x formula, ranked by
  price; one line chart, top 5 in color, the ranked list is its key), the
  trends chart and the fine print. portfolio.html
  is brokerage-style: account value, today's change, total gain, holdings.
  invest.html (an artist's "How will you invest?" page) keeps its Q Dollars
  box to one line ("You put $2Q into X. Worth $2.01Q now (+0.60%).") plus
  the chart; its top back link says "Back to Q Dollars" / "Back to your
  portfolio" when you came from there.
- `frontend/trends.js` — the trends chart on q-dollars.html: growth % over
  time for each current artist, with 4 toggles (YouTube views, YouTube subs,
  Instagram Reel views, Instagram followers), from saved snapshots
  (`GET /api/trends`, DB only, no API calls). Instagram Reel views = sum of
  views on recent Reels, saved per snapshot (`instagram.reel_views`).
- `frontend/back-link.js` — the "← Back to artists" link atop each profile
  (`data-back-link`) becomes "← Back to Q Dollars" / "your portfolio" /
  "previous weeks" etc. when you came from that page, and goes back to the
  same spot on it. New profile pages need the attribute + this script.
- `frontend/profile-blurb.js` — shows the artist's homepage blurb (seed.py
  `bio`, via `GET /api/artist/{slug}`) under "If you like" on each full
  profile. It also fills the `data-artist-trend` badge on each profile with the
  artist's change in Q dollars since their week opened (`q_pct` from
  `play.market()`, same number as the market board), not YouTube views.
  New profile pages need the `data-artist-blurb` slot + this script.
- `backend/refresh.py` — the ONLY place API keys are used. Spotify Client
  Credentials flow; YouTube resolves a channel id from the artist's video URL
  once and caches it on the artist row.
- Merch + concerts: seed.py `LINKS` ({slug: merch_url / tickets_url}) is
  applied to every artist of any week on startup (db.sync_seed); the invest
  page shows "Coming soon" when empty. Web search finds nothing for these
  small acts: read each artist's own link-in-bio page (Instagram bio link,
  Linktree, hoo.be, their site) and only add links you can open and confirm.
  Re-check every artist when a new week drops.
- API quota meter (`usage.note`, `python -m backend.usage`, admin
  `GET /api/usage`): counts YouTube units (10k/day) and Instagram calls
  (200/hour), emails the owner at 70%, stops that service at 90% until the
  window resets. Needs RESEND_API_KEY + NOTIFY_EMAIL on Render. Spotify
  429 blocks also email.
- `backend/spotify_stats.py` — Spotify monthly listeners, followers, top
  songs + streams, top cities from an unofficial outside service
  (`SPOTIFY_STATS_URL`, temporary tunnel address; see DATA_SOURCES.md).
  Saved per artist for a day in api_cache, fetched only in the scheduled
  refresh, for weeks from `spotify_stats.FROM_WEEK` (2026-12-15). Snapshot
  columns `spotify_listeners`, `spotify_streams`, `spotify_tracks` (JSON).
  Shown first on the homepage screens and profile charts, and part of the
  Q dollars average from `play.SPOTIFY_FROM` (earlier picks unchanged).
  The scraper runs on the owner's Mac (~/spotify-stats-api), so the live
  server never calls it: `backend/spotify_sync.py` (hourly via launchd,
  `scripts/spotify-sync-install.sh [--live|--off]`) fetches when the saved
  copy is ~a day old, starting/stopping the scraper, and writes only
  api_cache rows (never syncs seed.py). The server's refresh copies saved
  numbers under 3 days old into snapshots (`spotify_stats.for_snapshot`)
  and emails once a day when they go stale. Live since the Dec 15 week.
- `backend/lastfm.py` — Last.fm listeners + scrobbles per snapshot
  (`LASTFM_API_KEY`). Matched by name; seed.py `lastfm_name` overrides.
- `backend/spotify.py` — the Spotify data this tier DOES return: artist image +
  discography (albums/singles with art + release dates). Powers the
  "Discography" modal via `GET /api/artist/{slug}/spotify`. Token + album
  responses are cached in-process. NOTE: this tier caps the albums `limit` at
  10, so `get_albums` paginates; and it 400s above that.
- `backend/app.py` — routes + static mounts. `/api/*` is defined before the
  static mounts so it takes precedence.
- `frontend/app.js` — renders featured card + grid ("Week of November 30th")
  and signup. The old "Refresh stats" button is gone; `POST /api/refresh`
  still exists for admin use (localhost or `X-Admin-Token`).
- Reels play from the saved video file (`top-reels` / `hero-reel` return
  `video` + `thumb`) in the phone cards, the phone feed and the phone profile
  tile: muted autoplay while on screen, one tap for sound. Instagram's
  embed (two taps: one to wake it, one to play) is only the fallback when a
  saved link has expired.
- `frontend/feed.js` — the homepage artists as a full-screen feed, on phones
  and computers (the phone cards / reels-phone.js are only the fallback).
  One artist per screen; the name is pinned at the top in their font and
  links to their profile. Sideways from the photo screen (app.js
  `feedIntro`) into their top 5 reels: phones one reel per screen, one
  swipe = one whole reel (like Instagram), computers tall reel cards that scroll
  freely (no snapping; the owner found snapping sticky) plus arrows.
  Only ONE reel on the page is live (video loaded and playing) at a time;
  every other reel is a still thumbnail (several playing at once slowed the
  site down). Phones: swiping to a reel starts it. Computers: the arrows
  move to the next / previous reel and start it, or click a still. The
  live reel stays live while 60%+ on screen, else the one nearest the
  middle takes over; the old one is stopped and its video unloaded.
  reels-phone.js (the fallback) follows the same one-live-reel rule.
  The week's "hot pick" gets a fire badge.
  Computers: the photo is half the screen, reels start right beside it.
  Sound: one tap turns it on for the whole feed (each reel you move to
  plays with sound); tap the reel you're hearing to mute. Never add a reel
  that doesn't play on other sites (check /embed first); seed.py
  `FIRST_REELS` can put one reel first.
- Hot pick: `play.market()` marks the week's biggest gainer `hot` when it's up
  `HOT_MIN_PCT` (5%) or more; shown on the market rows and the feed.
- `frontend/profile-phone.js` — was the phone profile's 4th photo tile (the
  profile reel). The reel box is gone from every profile, so it now does
  nothing; new profile pages don't need it.
- `frontend/touch.css` — phone/tablet-only rules (`hover: none` + coarse
  pointer), on every page: ~44px tap room for links and buttons (link rows on
  profiles are `.qd-links`), no rail arrows. The computer look is untouched.
  Phones also load less: 48 covers in the hero wall (covers.js), only the reel
  on screen (reels-phone.js), smaller video photos (bg-video.js). record.js
  says "Tap a song." on phones.
- `frontend/site.webmanifest` + `app-icon-192/512.png` (+ the apple-* meta
  tags in every page head) — Add to Home Screen opens the site like an app,
  named Quigley Discovery, with the green Q icon. New pages need the same head
  tags and `touch.css`.
- `frontend/archive.html` — "See Previous Weeks": every published week from
  `/api/weeks` + `/api/artists?week=`, as a plain text list (newest week
  first, no photos) with a "Sound" genre dropdown.
- `backend/email_draft.py` + `backend/email_art.py` — the weekly mailing-list
  email (`.venv/bin/python -m backend.email_draft`, needs Pillow locally).
  Draws the header and artist names (in their own fonts) as images into
  `frontend/email/<week>/` (push before sending; also the "view in browser"
  page) and writes `emails/week-<week>.html` to paste into a Kit broadcast.
  Sends nothing. Intro text is `INTRO` in email_draft.py.
- `backend/play.py` + `frontend/play.js` + `frontend/portfolio.html` — accounts
  and the play-money game, called "Q dollars" (amounts shown as "$10Q", "$1.03Q"; never "Q$10") on the site (never "play money"; no cash value): $10/week, $1 to $5 per artist,
  "index fund" = $2 each, picks start growing when the user confirms them (or at the
  Monday Pacific lock if they never do), valued once a day at midnight
  Pacific (`daily_close`), then move indefinitely with 20x the
  average % growth of YouTube views and Instagram followers (50/50), floored
  at 0, from saved snapshots (no API calls). refresh.py keeps snapshotting
  past weeks' artists once a day so old picks keep moving.
  Email + password (PBKDF2), session cookie `qd_session`. Tables `users`,
  `sessions`, `investments`, `confirmations` (a user's "Confirm my picks"
  for a week; confirmed picks can't change) in db.py. Portfolio growth
  chart: `GET /api/portfolio/history`. `frontend/profile-q.js` (a "your Q$"
  line, needs a `data-artist-q` slot) is no longer on profiles; see future
  work. Display names are public, so
  `backend/names.py` refuses profane/sexual/hateful names, site/staff names
  and artist names at sign-up; fix misses with `python -m backend.play
  --rename "Old" "New"` or `--hide "Name"` (add USE_LIVE_DB=1 for the live DB).
- Instagram gate + click counts (`frontend/ig-click.js`, `ig_clicks` table,
  `play.check_unlocks`): a logged-in player has to click through to an
  artist's Instagram (button on the Invest page, or any of their Instagram
  links on the profile) before they can put MORE Q dollars into that artist;
  the index fund only needs the week's featured artist (`is_featured`).
  Enforced in `POST /api/play`, so portfolio edits are gated too; picks made
  before the gate stay, and lowering is always allowed. It cannot check that
  they really followed (Instagram doesn't say), only that they clicked. Every
  click (logged in or not, deduped per person per artist per 10 minutes) is
  saved; read the weekly counts with `python -m backend.db --ig-clicks`
  (add USE_LIVE_DB=1 for the live site) or `GET /api/ig-clicks` (admin token).
  New profile pages need `<script src="/ig-click.js" defer>`.
- `frontend/styles.css` — design tokens in `:root`; `--accent` drives theme.

## Conventions

- Keys come from env (`.env`, loaded via python-dotenv). Never hardcode or log
  secrets. Never expose them to the front end.
- Per-artist fetch failures are collected (not raised) so one bad lookup doesn't
  abort the whole refresh — see `refresh.refresh_week()` `errors` lists.
- `data.db` and `.env` are gitignored. The local SQLite DB is disposable; it
  rebuilds from `seed.py`. The production Postgres DB is NOT disposable (it
  holds the stats history).
- Image/font filenames in `assets/` are content hashes from the original design.
  Map artist → photo in `seed.py` (`card_photo`), not in markup.

## Run / common tasks

```bash
pip install -r requirements.txt
cp .env.example .env            # add Spotify/YouTube keys
uvicorn backend.app:app --reload  # local: SQLite + saved data only
python -m backend.db --pull-live  # copy the live site's saved data down
LIVE_APIS=1 python -m backend.refresh  # take a snapshot (spends quota)
python -m backend.db --publish  # add seed.py's week, keep earlier weeks (archive)
python -m backend.db --reseed   # wipe ALL weeks + stats, reseed current week only
```

**No push until the week is complete (owner's rule, Dec 16, 2026).** Every
`git push` runs `scripts/git-hooks/pre-push` (turned on with
`git config core.hooksPath scripts/git-hooks`), which runs
`.venv/bin/python -m backend.check_ready` and stops the push if anything is
missing. Never bypass it (`--no-verify`) unless the owner says so for that
push. It reads seed.py's `CURRENT_WEEK` against the LIVE database
(read-only, no API calls) and needs, for every artist: blurb, tag, card +
3 profile photos, profile page, Spotify / Apple Music ids, ticker, nothing
marked TODO, Spotify numbers saved by the Mac job (`--live`, under 3 days
old), and 5 picks in `MUSIC_REELS` that each have a saved video. Once the
week is live it also needs Spotify listeners in each artist's newest
snapshot and runs `backend.check_live` (reels and photos really load on
the site).

Getting a new week through it BEFORE publishing: a few days ahead, put the
artists on the live watch list with their final slugs
(`USE_LIVE_DB=1 python -m backend.watch add <slug> "<Name>" --instagram <url>`),
so the server saves their Instagram reels (with videos) once a day; the Mac
job already fetches Spotify numbers for seed.py's draft artists. Pick 5
reels per artist from those saved videos. After the push, run
`backend.check_live` again and look at the homepage feed yourself.

## Protecting the free API allowances (read before touching any fetch code)

Local work and the live site share the same Spotify / YouTube / Instagram
keys, so local calls spend the live site's allowance. Spotify has already
blocked the app for ~20h after repeated local restarts. `backend/usage.py`
enforces:

- **Live calls only inside the scheduled refresh** (`usage.scheduled()`), and
  only on the host (`RENDER`) or with `LIVE_APIS=1`. Everywhere else every
  fetch serves the saved copy in `api_cache` or raises `OfflineError`; no
  visitor request can call an API. Drafts of a new week therefore
  show no live data for new artists, by design.
- **Rate-limit blocks are saved in the DB** (`blocked:spotify`,
  `blocked:instagram`), so restarts wait them out instead of retrying.
- Saved copies: Spotify 24h, Instagram 12h, YouTube 6h. A stats refresh
  reuses the saved Instagram follower count. Spotify skips compilations.
- When researching new artists, look IDs up once (prefer the artist's public
  pages/Linktree over API calls) and stop at the first 429.

## Known caveats / future work

- **Mark your investment on artist profiles.** The old text line ("You put
  Q$2 into ... Worth Q$2 now", `profile-q.js`) was removed from profiles in
  Dec 2026 as too confusing. Still to figure out: a simpler way to show a
  signed-in user that they've backed this artist.

- Spotify's API does **not** expose "monthly listeners" (only followers +
  popularity). Monthly listeners would need a paid provider (Chartmetric,
  Songstats) or scraping — intentionally not implemented.
- `profile_href` / `invest_href` point at the old `.dc.html` filenames from the
  mockup; those per-artist pages don't exist yet.
