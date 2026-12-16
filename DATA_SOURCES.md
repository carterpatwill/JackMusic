# What data is available (and what isn't)

Plain-language reference for what stats and content this site can pull from
each music service. Written so a non-technical owner — or a Claude Code agent
picking up the project — knows exactly what's at hand before asking for a
feature. Status reflects what was actually tested on this project's API access,
not just what the services advertise.

Last verified: Nov 2026.

---

## YouTube — the main stats source ✅ LIVE & FREE

Connected and working now. Powers the "N views · N subscribers" line and the
growth badge on each artist card. Free API key (in `.env` as `YOUTUBE_API_KEY`).

**Available:**
- ✅ Subscriber count
- ✅ Total channel views
- ✅ Video count
- ✅ Per-video **views, likes, comments** *(not shown yet — easy to add)*
- ✅ Newest upload / latest release *(not shown yet — easy to add)*
- ✅ Channel info: creation date, country, description, thumbnail

**Not available:**
- ❌ Watch time, audience retention, viewer demographics — these are
  "channel owner only." We can't get them for artists we don't own.

**Notes:**
- Some artists' tracks live on auto-generated "Artist - Topic" channels, which
  show **0 subscribers but real view counts** (e.g. Doov). Pin the artist's
  official channel to fix subs.
- Quota is 10,000 free units/day; a full refresh costs ~5–10. Effectively
  unlimited for this use.

---

## Spotify — images & discography only ⚠️ NO STATS

Connected and working, but **only for content, not numbers.** This app's access
tier returns a stripped-down response. Powers the "Listen Now" links and the
"Discography" pop-up. Keys in `.env` (`SPOTIFY_CLIENT_ID` / `_SECRET`).

**Available:**
- ✅ Artist photo
- ✅ Discography — albums & singles with **cover art, release dates, type,
  track counts**
- ✅ Links to artist / album / track pages

**NOT available (confirmed blocked, even for Drake/Taylor Swift):**
- ❌ Follower count
- ❌ Popularity score
- ❌ Monthly listeners *(Spotify never offers this in any API)*
- ❌ Genres, top tracks (returns "forbidden")

**To unlock the numbers** you'd need Spotify's **Extended Quota Mode** (an
application aimed at commercial apps, not guaranteed) or a paid data provider
(see below). For now: **do not expect any Spotify stats** — use it for the
Listen button and discography only.

---

## Spotify stats service: monthly listeners ⚠️ UNOFFICIAL, LOCAL DRAFT ONLY

`backend/spotify_stats.py`, env `SPOTIFY_STATS_URL` (no key). A small
outside service that reads Spotify's PUBLIC artist page in a fresh,
signed-out browser (no Spotify account involved; we send it only public
artist ids). Tried Dec 14 2026.

- ✅ Monthly listeners (exact), followers, top 10 songs with all-time stream
  counts, top 5 listener cities, bio. `/search?name=` finds artist ids.
- ⚠️ Unofficial scraping: can break when Spotify changes its page, and it
  runs on the owner's computer behind a temporary trycloudflare.com address
  that changes on every restart (update the env var) and is down when that
  computer is off. A failed call keeps the last saved copy and pauses an hour.
- ⚠️ "Streams" = the top songs only (not the whole catalog), and Spotify's
  "Popular" list changes, so stream growth compares the same songs.
- Fetched once a day per artist inside the scheduled refresh, for artists
  from the week of Dec 15 2026 on; counts toward Q dollars from that week.

---

## Last.fm — listening sample ⏸ WIRED IN, OFF (no `LASTFM_API_KEY`)

Since Dec 2026 Last.fm API keys need a Pro account ($4.99/mo), so this is
off; it switches on if a key is ever added. `backend/lastfm.py`;
each snapshot saves `lastfm_listeners` + `lastfm_playcount` (all-time
scrobbles). Saved for 6h; error 29 blocks it for an hour.

- ✅ Listeners (unique people who ever logged a play) + total scrobbles
- ⚠️ A sample, not a census: only plays by Last.fm users who connected their
  Spotify / Apple Music / etc. Skews indie, older, music-nerd. Fine for
  week-over-week direction; small artists can have tiny, jumpy counts.
- ⚠️ Matched by artist NAME. Same-name acts get merged; set `lastfm_name` in
  seed.py to fix the spelling, or `""` to skip an artist.

---

## iTunes Search API — song previews ✅ LIVE & FREE (no key)

Powers the record player on profiles: up to 10 songs per artist with album
art and a 30-second preview clip (Spotify's tier gives neither previews nor
top tracks; Deezer's catalog missed most of our artists). `backend/previews.py`,
fetched only in the scheduled refresh. Each artist's full catalog by Apple
artist id (seed.py `APPLE_MUSIC_IDS`). Apple gives no popularity, so songs are
ranked by the YouTube views of the matching video (saved uploads), then
newest.

---

## Not connected yet — options on the table

These work but aren't wired in. Ask to add any of them.

| Source | Stats you'd get | Cost | Setup |
|--------|-----------------|------|-------|
| **Deezer** | Fan count (followers) | Free | None (no key) — but slow-moving, small US audience |
| **Songstats** | **Spotify monthly listeners + followers**, playlist adds, cross-platform (Apple, TikTok…) | Paid | API key — the only route to real Spotify numbers |
| **Chartmetric** | Everything, deepest + demographics | $$$ | Enterprise |

**Not realistically available:** Instagram / TikTok follower counts (no free
official API — would need a paid provider or scraping).

---

## How "growth %" works (any source)

The green "+X% views" badge is **not** given by any service — the site builds it
itself. Each time you click **Refresh stats**, it saves a snapshot of the
current numbers. The growth % is the change between your last two snapshots.

- First refresh = a baseline (badge says "baseline set").
- Second refresh (later — next day/week) = the first real growth %.
- So the trend is only as fresh as your last refresh, and needs two to appear.

This works for **any** number above (YouTube, Last.fm, Deezer, etc.).

---

## Quick summary — what's on the cards today

- **Numbers:** YouTube views + subscribers (free, live)
- **Growth badge:** week-over-week YouTube view change (from snapshots)
- **Content:** Spotify "Listen Now" link + full "Discography" pop-up with art
- **Stat-less:** Tomb (no YouTube) — would need Last.fm or Deezer to cover him
