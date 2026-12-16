"""The Mac's daily Spotify job: fetch Spotify monthly listeners, followers,
top songs and top cities from the scraper on this Mac and save them into
the database, where the site's own refresh picks them up (spotify_stats.py).

    .venv/bin/python -m backend.spotify_sync            # local data.db
    USE_LIVE_DB=1 .venv/bin/python -m backend.spotify_sync   # the live site's DB
    ... --force      fetch even if the saved numbers are fresh
    ... --dry-run    say what it would do, fetch nothing

Run every hour by launchd (scripts/com.quigleydiscovery.spotify-sync.plist).
Most runs do nothing: it only fetches when the newest saved numbers for an
artist are older than EVERY (about a day), so a Mac that was off or asleep
catches up on its next run. It starts the scraper (~/spotify-stats-api) if
it isn't running and stops it again afterwards.

Safe against the live DB: it never syncs seed.py or changes tables; it only
writes api_cache rows ("spotifystats:<spotify id>"). It sends the scraper
nothing but public Spotify artist ids.
"""

import argparse
import os
import subprocess
import sys
import time
from urllib.parse import urlparse

import requests

EVERY = 20 * 3600          # fetch again once the saved copy is this old
SCRAPER_DIR = os.path.expanduser(os.environ.get("SPOTIFY_STATS_DIR", "~/spotify-stats-api"))
DEFAULT_URL = "http://127.0.0.1:8010"


def _artists(db, spotify_stats):
    """(name, spotify id) for every artist from FROM_WEEK on: the database's,
    plus this week's draft in seed.py so a new week launches with numbers."""
    conn = db.connect()
    rows = conn.execute(
        "SELECT name, spotify_id FROM artists WHERE week_of >= ? AND spotify_id IS NOT NULL "
        "ORDER BY week_of DESC, sort_order",
        (spotify_stats.FROM_WEEK,),
    ).fetchall()
    conn.close()
    out = {r["spotify_id"]: r["name"] for r in rows if r["spotify_id"]}
    from . import seed

    if seed.CURRENT_WEEK >= spotify_stats.FROM_WEEK:
        for a in seed.ARTISTS:
            if a.get("spotify_id"):
                out.setdefault(a["spotify_id"], a["name"])
    return [(name, sid) for sid, name in out.items()]


def _up(url):
    try:
        return requests.get(url + "/", timeout=3).ok
    except requests.RequestException:
        return False


def _start_scraper(url):
    """Start the scraper in the background; returns the process (or exits)."""
    port = str(urlparse(url).port or 8010)
    exe = os.path.join(SCRAPER_DIR, ".venv", "bin", "uvicorn")
    if not os.path.exists(exe):
        sys.exit(f"The scraper isn't installed at {SCRAPER_DIR} (no .venv/bin/uvicorn).")
    proc = subprocess.Popen([exe, "main:app", "--host", "127.0.0.1", "--port", port],
                            cwd=SCRAPER_DIR, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(60):
        if _up(url):
            return proc
        time.sleep(0.5)
    proc.terminate()
    sys.exit("Started the scraper but it never answered.")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m backend.spotify_sync", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)

    os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from dotenv import load_dotenv

    load_dotenv(".env")
    os.environ.setdefault("SPOTIFY_STATS_URL", DEFAULT_URL)
    os.environ["LIVE_APIS"] = "1"   # lets spotify_stats call the scraper (nothing else is called here)

    from . import db, spotify_stats, usage

    live = os.environ.get("USE_LIVE_DB", "").strip() == "1"
    if live and not db.using_postgres():
        sys.exit("USE_LIVE_DB=1 but no DATABASE_URL in .env, so this would only change data.db.")
    where = "the LIVE database" if live else "the local data.db"

    artists = _artists(db, spotify_stats)
    now = time.time()
    due = [(n, i) for n, i in artists
           if args.force or (spotify_stats.saved_at(i) or 0) < now - EVERY]
    stamp = time.strftime("%Y-%m-%d %H:%M")
    if not due:
        print(f"[{stamp}] Spotify numbers in {where} are fresh for all {len(artists)} artists. Nothing to do.")
        return 0
    if args.dry_run:
        print(f"[{stamp}] Would fetch {len(due)} of {len(artists)} into {where}: " + ", ".join(n for n, _ in due))
        return 0

    url = spotify_stats.base_url()
    started = None
    if not _up(url):
        if urlparse(url).hostname not in ("127.0.0.1", "localhost"):
            sys.exit(f"The scraper at {url} isn't answering.")
        started = _start_scraper(url)

    # This run fetches fresh, whatever an earlier failure paused.
    db.cache_put(f"blocked:{spotify_stats.SERVICE}", {"until": 0})
    ok, failed = 0, []
    try:
        for name, sid in due:
            try:
                conn = db.connect()  # drop the saved copy's freshness so artist_stats fetches
                conn.execute("UPDATE api_cache SET fetched_at = 0 WHERE key = ?", (f"spotifystats:{sid}",))
                conn.commit()
                conn.close()
                with usage.scheduled():
                    sp = spotify_stats.artist_stats(sid)
                if (spotify_stats.saved_at(sid) or 0) < now:
                    raise RuntimeError("the scraper stopped answering; kept the old numbers")
                print(f"  {name:<16} {sp['monthly_listeners']:>9,} monthly listeners")
                ok += 1
            except Exception as e:  # noqa: BLE001 - one artist shouldn't stop the rest
                failed.append(f"{name} ({e})")
    finally:
        if started:
            started.terminate()
            try:
                started.wait(timeout=15)
            except subprocess.TimeoutExpired:
                started.kill()
    print(f"[{stamp}] Saved Spotify numbers for {ok} of {len(due)} artists into {where}."
          + (f" Failed: {'; '.join(failed)}" if failed else ""))
    return 1 if failed and not ok else 0


if __name__ == "__main__":
    sys.exit(main())
