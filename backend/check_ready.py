"""Ready to push? The gate every push to GitHub (= the live site) must pass.

    .venv/bin/python -m backend.check_ready

The owner's rule (Dec 16, 2026): the site may not be pushed until this
week's artists are complete: Spotify numbers saved, reels saved with
working videos, photos, blurbs, links. scripts/git-hooks/pre-push runs this
before every `git push` and stops the push when anything is missing. Don't
get around it (no `git push --no-verify`) unless the owner says so for that
push.

It checks seed.py's CURRENT_WEEK against the LIVE database, read-only (no
API calls, nothing written, seed.py is never synced):

  every artist of the week
    - blurb, genre tag, card photo, 3 profile photos, profile page,
      Spotify id, Apple Music id, ticker, nothing marked TODO
    - Spotify numbers saved in the live DB (by the Mac job,
      backend/spotify_sync.py) and under 3 days old
    - at least 5 reels picked in seed.py MUSIC_REELS, each with a saved
      video in the live DB (saved by the live refresh: for a week that isn't
      published yet, put the artists on the watch list a few days ahead,
      `USE_LIVE_DB=1 python -m backend.watch add ...`, so the server saves
      their Instagram reels before launch)
  once the week is live, also
    - each artist's newest snapshot on the site has Spotify monthly
      listeners (else the homepage card shows none)
    - backend.check_live: the reels and photos really load on the site

Exits 1 and lists every problem when the week isn't ready.
"""

import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WANT_REELS = 5


def _live_env():
    from dotenv import load_dotenv

    load_dotenv(os.path.join(ROOT, ".env"))
    os.environ["USE_LIVE_DB"] = "1"
    if not os.environ.get("DATABASE_URL"):
        sys.exit("check_ready: DATABASE_URL isn't in .env, so the live database can't be "
                 "checked. Not ready to push.")


def _code(url):
    return (url or "").rstrip("/").split("/")[-1]


def check():
    _live_env()
    from . import db, instagram, seed, spotify_stats

    week = seed.CURRENT_WEEK
    conn = db.connect()  # read-only use below; never init_db (that would publish)
    published = {r["slug"] for r in conn.execute(
        "SELECT slug FROM artists WHERE week_of = ?", (week,)).fetchall()}
    conn.close()
    live_week = bool(published)
    print(f"Week of {week} ({'live' if live_week else 'not published yet'}), checked against the live database")

    problems = []
    for a in seed.ARTISTS:
        slug, name = a["slug"], a["name"]
        bad = []

        # What's in the repo.
        if not (a.get("bio") or "").strip():
            bad.append("no blurb")
        if not a.get("tag"):
            bad.append("no genre tag")
        if any("TODO" in str(v) for v in a.values()):
            bad.append("something is still marked TODO in seed.py")
        card = a.get("card_photo")
        if not card:
            bad.append("no card photo (card_photo)")
        elif not os.path.exists(os.path.join(ROOT, "assets", card)):
            bad.append(f"card photo assets/{card} is missing")
        for i in (1, 2, 3):
            if not os.path.exists(os.path.join(ROOT, "assets", "profile-photos", f"{slug}-{i}.jpg")):
                bad.append(f"profile photo assets/profile-photos/{slug}-{i}.jpg is missing")
        href = (a.get("profile_href") or "").lstrip("/")
        if not href or not os.path.exists(os.path.join(ROOT, "frontend", href)):
            bad.append(f"profile page frontend/{href or '?'} is missing")
        if not getattr(seed, "APPLE_MUSIC_IDS", {}).get(slug):
            bad.append("no Apple Music id (APPLE_MUSIC_IDS)")
        if not getattr(seed, "TICKERS", {}).get(slug):
            bad.append("no ticker (TICKERS)")

        # Spotify numbers, saved in the live DB by the Mac job.
        sid = a.get("spotify_id")
        if not sid:
            bad.append("no Spotify id")
        else:
            at = spotify_stats.saved_at(sid)
            stats = (spotify_stats.saved(sid) or {})
            if at is None:
                bad.append("no Spotify numbers saved in the live DB (is the Mac job on --live?)")
            elif time.time() - at > spotify_stats.STALE_AFTER:
                bad.append(f"Spotify numbers are {int((time.time() - at) // 86400)} days old")
            elif stats.get("monthly_listeners") is None:
                bad.append("saved Spotify numbers have no monthly listeners")

        # Reels: hand-picked, each with a video saved by the live refresh.
        picks = list(getattr(seed, "MUSIC_REELS", {}).get(slug) or [])
        user = instagram.username_from_url(a.get("instagram_url"))
        saved = db.cache_get(f"instagram:profile:{user}") if user else None
        posts = ((saved or {}).get("posts") or []) + ((saved or {}).get("picked") or [])
        with_video = {_code(p.get("url")) for p in posts if p.get("video")}
        playable = [c for c in picks if c in with_video]
        if not user:
            bad.append("no Instagram link")
        elif saved is None:
            bad.append(f"no Instagram reels saved in the live DB for @{user} yet "
                       "(watch-list them ahead of launch so the server saves them)")
        if len(picks) < WANT_REELS:
            bad.append(f"only {len(picks)} of {WANT_REELS} reels picked in MUSIC_REELS")
        if saved is not None and len(playable) < WANT_REELS:
            missing = [c for c in picks if c not in with_video]
            bad.append(f"only {len(playable)} of {WANT_REELS} picked reels have a saved video"
                       + (f" (no video: {', '.join(missing)})" if missing else ""))

        # Once live: the homepage card's Spotify number comes from the newest snapshot.
        if live_week and slug in published:
            conn = db.connect()
            row = conn.execute(
                "SELECT s.spotify_listeners AS l FROM snapshots s JOIN artists x ON x.id = s.artist_id "
                "WHERE x.slug = ? ORDER BY s.captured_at DESC LIMIT 1", (slug,)).fetchone()
            conn.close()
            if not row or row["l"] is None:
                bad.append("the site's newest snapshot has no Spotify monthly listeners "
                           "(fills in at the next scheduled snapshot)")

        print(f"  {'OK ' if not bad else 'BAD'} {name}: {len(playable)}/{len(picks)} picked reels with video")
        for b in bad:
            print(f"      - {b}")
        problems += [f"{name}: {b}" for b in bad]

    if live_week:
        from . import check_live
        print()
        problems += check_live.check()
    return problems


def main():
    problems = check()
    if problems:
        print(f"\nNOT READY: {len(problems)} problem(s). Don't push until they're fixed.")
        sys.exit(1)
    print("\nReady: every artist has Spotify numbers, 5 saved reels, photos and a blurb.")


if __name__ == "__main__":
    main()
