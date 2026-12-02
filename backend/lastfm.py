"""Last.fm artist stats: listeners and all-time scrobbles (plays logged by
Last.fm users from Spotify, Apple Music, YouTube Music and so on).

Env:  LASTFM_API_KEY  - free key from https://www.last.fm/api/account/create

Same rules as the other services (see usage.py): live calls only on the host
or with LIVE_APIS=1; answers are saved in api_cache for 6 hours; a rate-limit
answer (error 29) blocks Last.fm for an hour, saved in the DB.

Last.fm matches artists by NAME. If two acts share a name, set "lastfm_name"
on the artist in seed.py to the exact Last.fm spelling (or "" to skip).
"""

import os

import requests

from . import db, usage

API = "https://ws.audioscrobbler.com/2.0/"
MAX_AGE = 6 * 3600
TIMEOUT = 15
HEADERS = {"User-Agent": "QuigleyDiscovery/1.0 (independent music discovery site)"}


class LastfmError(RuntimeError):
    pass


def configured():
    return bool(os.environ.get("LASTFM_API_KEY", "").strip())


def artist_stats(name):
    """{"listeners", "playcount", "name", "url"} for an artist, or None if
    Last.fm has no artist by that name."""
    name = (name or "").strip()
    if not name:
        return None
    key = f"lastfm:artist:{name.lower()}"
    cached = db.cache_get(key, MAX_AGE)
    if cached is not None:
        return cached.get("stats")
    if not usage.live_apis():
        stale = db.cache_get(key)
        if stale is not None:
            return stale.get("stats")
        usage.require_live("Last.fm")
    if usage.is_blocked("lastfm"):
        stale = db.cache_get(key)
        if stale is not None:
            return stale.get("stats")
        raise LastfmError("rate-limited; waiting it out")

    try:
        r = requests.get(API, headers=HEADERS, timeout=TIMEOUT, params={
            "method": "artist.getinfo", "artist": name, "autocorrect": 0,
            "api_key": os.environ["LASTFM_API_KEY"], "format": "json",
        })
        data = r.json()
    except (requests.RequestException, ValueError) as e:
        raise LastfmError(type(e).__name__)

    err = data.get("error")
    if err == 29 or r.status_code == 429:
        usage.block("lastfm", 3600)
        raise LastfmError("rate-limited")
    if err == 6:  # artist not found
        db.cache_put(key, {"stats": None})
        return None
    if err:
        raise LastfmError(f"error {err}: {data.get('message', '')[:120]}")

    a = data.get("artist") or {}
    s = a.get("stats") or {}
    stats = {
        "name": a.get("name"),
        "url": a.get("url"),
        "listeners": int(s["listeners"]) if s.get("listeners") else None,
        "playcount": int(s["playcount"]) if s.get("playcount") else None,
    }
    db.cache_put(key, {"stats": stats})
    return stats
