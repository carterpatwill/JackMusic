"""Spotify numbers the official API won't give us on this tier: monthly
listeners, followers, top songs with stream counts, top listener cities.

They come from a small outside service (env SPOTIFY_STATS_URL) that reads
Spotify's PUBLIC artist page in a fresh, signed-out browser: no Spotify
account or key is involved, and nothing from .env is ever sent to it, only
public Spotify artist ids. It's unofficial (it reads the web page), so it
can break or vanish; then the site just keeps showing the last saved copy.

Same rules as every other source (see usage.py):
- Live calls only inside the scheduled refresh, on the host or with
  LIVE_APIS=1. Visitors only ever see the saved copy in api_cache.
- One call per artist per day at most (MAX_AGE): Spotify updates monthly
  listeners about once a day, and each call opens a browser on the far end.
- If the service is down, it's paused for an hour (saved in the DB) so a
  refresh doesn't wait on it artist after artist.

Env:  SPOTIFY_STATS_URL  e.g. http://127.0.0.1:8010 (no key).

How it runs: the scraper lives on the owner's Mac (~/spotify-stats-api), so
the live server can't reach it. Instead the Mac's hourly job
(backend/spotify_sync.py) fetches once a day and saves the answers straight
into the database's api_cache; the server's own refresh then copies the
saved numbers into each snapshot (for_snapshot) without calling anything.
If the Mac is off, the site keeps the last saved numbers and the next run
catches up; after STALE_AFTER the owner gets one email a day.
"""

import os
import time

import requests

from . import db, usage

MAX_AGE = 20 * 3600
STALE_AFTER = 3 * 86400  # older saved numbers aren't put in new snapshots
TIMEOUT = 90           # a cache miss on their side starts a headless browser
DOWN_PAUSE = 3600
SERVICE = "spotifystats"

# Q dollars and the Spotify columns of each snapshot only count from this
# week on (earlier weeks were played without them; see play.py).
FROM_WEEK = "2026-12-15"


class SpotifyStatsError(RuntimeError):
    pass


def base_url():
    return os.environ.get("SPOTIFY_STATS_URL", "").strip().rstrip("/")


def configured():
    return bool(base_url())


def _key(spotify_id):
    return f"spotifystats:{spotify_id}"


def saved(spotify_id):
    """The last saved answer for an artist (any age), or None. Never calls out."""
    if not spotify_id:
        return None
    row = db.cache_get(_key(spotify_id))
    return row.get("stats") if row else None


def streams_total(stats):
    """Sum of the top songs' all-time streams (Spotify shows up to 10)."""
    tracks = (stats or {}).get("top_tracks") or []
    vals = [t.get("streams") for t in tracks if t.get("streams") is not None]
    return sum(vals) if vals else None


def artist_stats(spotify_id):
    """{"monthly_listeners", "followers", "top_tracks", "top_cities", "bio", ...}
    for a Spotify artist id. Saved for MAX_AGE; outside the scheduled refresh
    only the saved copy is returned (or OfflineError)."""
    if not spotify_id:
        return None
    key = _key(spotify_id)
    fresh = db.cache_get(key, MAX_AGE)
    if fresh is not None:
        return fresh.get("stats")
    stale = db.cache_get(key)
    if not usage.live_apis() or not configured() or usage.is_blocked(SERVICE):
        if stale is not None:
            return stale.get("stats")
        if not configured():
            raise SpotifyStatsError("SPOTIFY_STATS_URL is not set")
        if usage.is_blocked(SERVICE):
            raise SpotifyStatsError("paused for an hour after it didn't answer")
        usage.require_live("Spotify stats")

    url = f"{base_url()}/artist/{spotify_id}"
    try:
        r = requests.get(url, timeout=TIMEOUT,
                         params={"tracks": "true", "track_limit": 10, "about": "true"},
                         headers={"User-Agent": "QuigleyDiscovery/1.0"})
    except requests.RequestException as e:
        # Tunnel down / their computer off: wait an hour, keep the saved copy.
        db.cache_put(f"blocked:{SERVICE}", {"until": time.time() + DOWN_PAUSE})
        raise SpotifyStatsError(type(e).__name__)
    if r.status_code == 404:
        raise SpotifyStatsError("artist not found")
    if r.status_code >= 500 or r.status_code == 429:
        if r.status_code in (429, 503, 530):  # 530 = tunnel gone
            db.cache_put(f"blocked:{SERVICE}", {"until": time.time() + DOWN_PAUSE})
        raise SpotifyStatsError(f"HTTP {r.status_code}")
    try:
        data = r.json()
    except ValueError:
        raise SpotifyStatsError("not JSON (the address may have changed)")
    if data.get("artist_id") != spotify_id or data.get("monthly_listeners") is None:
        raise SpotifyStatsError("no monthly listeners in the answer")

    stats = {
        "name": data.get("name"),
        "monthly_listeners": data.get("monthly_listeners"),
        "followers": data.get("followers"),
        "top_tracks": [
            {"rank": t.get("rank"), "name": t.get("name"), "track_id": t.get("track_id"),
             "streams": t.get("streams")}
            for t in (data.get("top_tracks") or [])
        ],
        "top_cities": [
            {"city": c.get("city"), "listeners": c.get("listeners")}
            for c in (data.get("top_cities") or []) if c.get("city")
        ],
        "bio": data.get("bio"),
    }
    db.cache_put(key, {"stats": stats, "saved_at": time.time()})
    return stats


def saved_at(spotify_id):
    """When the saved answer was fetched (epoch seconds), or None."""
    row = db.cache_get(_key(spotify_id)) if spotify_id else None
    return (row or {}).get("saved_at") if row else None


def for_snapshot(spotify_id):
    """The numbers to put in a new snapshot. Calls the service only when it's
    configured here (the Mac); on the live server it's the copy the Mac
    saved, if under STALE_AFTER old. None = nothing usable."""
    if not spotify_id:
        return None
    if configured() and usage.live_apis():
        return artist_stats(spotify_id)
    at = saved_at(spotify_id)
    if at is None or time.time() - at > STALE_AFTER:
        return None
    return saved(spotify_id)


def check_stale(spotify_ids):
    """Email the owner (once a day) when the Mac hasn't sent Spotify numbers
    for STALE_AFTER. Run by the server's refresh."""
    ids = [i for i in spotify_ids if i]
    if not ids:
        return
    times = [saved_at(i) for i in ids]
    newest = max((t for t in times if t), default=None)
    if newest is not None and time.time() - newest <= STALE_AFTER:
        return
    days = int((time.time() - newest) // 86400) if newest else None
    usage.alert(
        f"spotifystats-stale:{time.strftime('%Y%m%d')}",
        "Spotify numbers haven't updated" + (f" in {days} days" if days else ""),
        "The Spotify monthly listeners on the site come from the job on your Mac "
        "(backend/spotify_sync.py), and it hasn't sent new numbers lately. The site is "
        "still showing the last saved ones. Check that the Mac is on and the job is "
        "loaded (launchctl list | grep spotify-sync), or run it by hand: "
        "USE_LIVE_DB=1 .venv/bin/python -m backend.spotify_sync")
