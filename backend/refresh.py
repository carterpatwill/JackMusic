"""Fetch live stats from Spotify + YouTube and store a snapshot per artist.

This is the ONLY place the API keys are used. It runs server-side (locally),
never in the browser, so the Spotify secret is never exposed.

Run standalone:   python -m backend.refresh
Or it's called by POST /api/refresh in app.py (the UI "Refresh" button).

Keys come from the environment (.env):
    SPOTIFY_CLIENT_ID, SPOTIFY_CLIENT_SECRET, YOUTUBE_API_KEY
"""

import base64
import json
import os
import re
from datetime import datetime, timedelta, timezone

import requests

from . import db, instagram, lastfm, spotify_stats, usage

SPOTIFY_TOKEN_URL = "https://accounts.spotify.com/api/token"
SPOTIFY_ARTIST_URL = "https://api.spotify.com/v1/artists/{id}"
YT_VIDEOS_URL = "https://www.googleapis.com/youtube/v3/videos"
YT_CHANNELS_URL = "https://www.googleapis.com/youtube/v3/channels"

TIMEOUT = 15
PAST_ARTIST_EVERY = timedelta(hours=20)  # how often past weeks' artists get a snapshot
PAST_PER_RUN = 30  # past artists per refresh (6 refreshes a day -> up to 180 a day)
WATCH_EVERY = timedelta(hours=20)  # watch-list artists: about one snapshot a day


class RefreshError(RuntimeError):
    pass


# ---------------------------------------------------------------- Spotify ----
def _spotify_token():
    cid = os.environ.get("SPOTIFY_CLIENT_ID")
    secret = os.environ.get("SPOTIFY_CLIENT_SECRET")
    if not cid or not secret:
        raise RefreshError(
            "Missing SPOTIFY_CLIENT_ID / SPOTIFY_CLIENT_SECRET (see .env.example)"
        )
    auth = base64.b64encode(f"{cid}:{secret}".encode()).decode()
    resp = requests.post(
        SPOTIFY_TOKEN_URL,
        headers={"Authorization": f"Basic {auth}"},
        data={"grant_type": "client_credentials"},
        timeout=TIMEOUT,
    )
    resp.raise_for_status()
    return resp.json()["access_token"]


def _spotify_artist(token, spotify_id):
    resp = requests.get(
        SPOTIFY_ARTIST_URL.format(id=spotify_id),
        headers={"Authorization": f"Bearer {token}"},
        timeout=TIMEOUT,
    )
    resp.raise_for_status()
    data = resp.json()
    return {
        "followers": data.get("followers", {}).get("total"),
        "popularity": data.get("popularity"),
    }


# ---------------------------------------------------------------- YouTube ----
_VIDEO_ID_RE = re.compile(r"(?:youtu\.be/|v=|/embed/|/shorts/)([A-Za-z0-9_-]{11})")


def _extract_video_id(url):
    if not url:
        return None
    m = _VIDEO_ID_RE.search(url)
    return m.group(1) if m else None


_CHANNEL_ID_RE = re.compile(r"youtube\.com/channel/(UC[A-Za-z0-9_-]{22})")


def channel_id_from_url(api_key, url):
    """youtube_url in seed.py may be a channel URL (youtube.com/channel/UC...)
    or any video URL, in which case the video's channel is looked up."""
    m = _CHANNEL_ID_RE.search(url or "")
    if m:
        return m.group(1)
    vid = _extract_video_id(url)
    return _yt_channel_id_from_video(api_key, vid) if vid else None


def _yt_guard():
    if usage.is_blocked("youtube"):
        raise RefreshError("YouTube is paused at 90% of the daily quota.")
    usage.note("youtube", 1)


def _yt_channel_id_from_video(api_key, video_id):
    _yt_guard()
    resp = requests.get(
        YT_VIDEOS_URL,
        params={"part": "snippet", "id": video_id, "key": api_key},
        timeout=TIMEOUT,
    )
    resp.raise_for_status()
    items = resp.json().get("items", [])
    if not items:
        return None
    return items[0]["snippet"]["channelId"]


def _yt_channel_stats(api_key, channel_id):
    _yt_guard()
    resp = requests.get(
        YT_CHANNELS_URL,
        params={"part": "statistics", "id": channel_id, "key": api_key},
        timeout=TIMEOUT,
    )
    resp.raise_for_status()
    items = resp.json().get("items", [])
    if not items:
        return {"subs": None, "views": None}
    s = items[0]["statistics"]
    subs = None if s.get("hiddenSubscriberCount") else s.get("subscriberCount")
    return {
        "subs": int(subs) if subs is not None else None,
        "views": int(s["viewCount"]) if "viewCount" in s else None,
    }


# ------------------------------------------------------------------- Main ----
def refresh_week(week_of=None):
    """Fetch stats for every artist in the week and insert a snapshot row each.
    Returns a per-artist summary dict for the API response."""
    if not usage.live_apis():
        raise RefreshError("Live API calls are off on this machine (set LIVE_APIS=1 to take a snapshot).")
    week_of = week_of or db.latest_week()
    yt_key = os.environ.get("YOUTUBE_API_KEY")

    now = datetime.now(timezone.utc).isoformat()

    conn = db.connect()
    rows = conn.execute(
        "SELECT * FROM artists WHERE week_of = ? ORDER BY sort_order",
        (week_of,),
    ).fetchall()
    # Past weeks' artists keep being tracked (Q dollar picks keep moving with
    # them), about once a day (newest snapshot older than PAST_ARTIST_EVERY),
    # and at most PAST_PER_RUN per refresh, longest-waiting first, so a big
    # archive never turns into one burst of Instagram calls. Each costs 1
    # YouTube unit and 1 Instagram call.
    cutoff = (datetime.now(timezone.utc) - PAST_ARTIST_EVERY).isoformat()
    rows = list(rows) + list(conn.execute(
        "SELECT a.*, COALESCE((SELECT MAX(s.captured_at) FROM snapshots s "
        "WHERE s.artist_id = a.id), '') AS last_snap FROM artists a "
        "WHERE a.week_of < ? AND COALESCE((SELECT MAX(s.captured_at) FROM snapshots s "
        "WHERE s.artist_id = a.id), '') < ? "
        "ORDER BY last_snap ASC, a.week_of DESC, a.sort_order LIMIT ?",
        (week_of, cutoff, PAST_PER_RUN),
    ).fetchall())

    results = []
    for ar in rows:
        entry = {"slug": ar["slug"], "name": ar["name"], "errors": []}

        # Spotify: the official API gives no numbers on this tier (see
        # DATA_SOURCES.md). Monthly listeners, followers and top-song streams
        # come from spotify_stats.py (Spotify's public page, saved a day),
        # for artists from spotify_stats.FROM_WEEK on.
        followers = popularity = None
        sp_listeners = sp_streams = sp_tracks = None
        if ar["spotify_id"] and ar["week_of"] >= spotify_stats.FROM_WEEK:
            try:
                sp = spotify_stats.for_snapshot(ar["spotify_id"])
                if sp:
                    sp_listeners, followers = sp["monthly_listeners"], sp["followers"]
                    sp_streams = spotify_stats.streams_total(sp)
                    tracks = {t["track_id"]: t["streams"] for t in sp["top_tracks"]
                              if t.get("track_id") and t.get("streams") is not None}
                    sp_tracks = json.dumps(tracks) if tracks else None
            except Exception as e:  # noqa: BLE001
                entry["errors"].append(f"spotify: {e}")

        # --- YouTube (resolve channel id once, then cache it) ---
        subs = views = None
        channel_id = ar["youtube_channel_id"]
        if yt_key and ar["youtube_url"]:
            try:
                if not channel_id:
                    channel_id = channel_id_from_url(yt_key, ar["youtube_url"])
                    if channel_id:
                        conn.execute(
                            "UPDATE artists SET youtube_channel_id = ? WHERE id = ?",
                            (channel_id, ar["id"]),
                        )
                if channel_id:
                    yt = _yt_channel_stats(yt_key, channel_id)
                    subs, views = yt["subs"], yt["views"]
            except Exception as e:  # noqa: BLE001
                entry["errors"].append(f"youtube: {e}")

        # --- Instagram: the follower count is 1 call (or free, from a saved
        # profile under 12 hours old). Reel views come only from the saved
        # profile (refilled for this week's artists twice a day by the chart
        # warm-up), so a snapshot never pages through posts. ---
        ig_followers = ig_views = None
        ig_user = instagram.username_from_url(ar["instagram_url"])
        if ig_user and instagram.configured():
            try:
                ig_followers = instagram.followers(ig_user)
                ig_views = instagram.reel_views(ig_user, fetch=False)
            except Exception as e:  # noqa: BLE001
                entry["errors"].append(f"instagram: {e}")

        # --- Last.fm (listeners + all-time scrobbles; saved for 6 hours) ---
        lf_listeners = lf_plays = None
        lf_name = ar["name"] if ar["lastfm_name"] is None else ar["lastfm_name"]
        if lastfm.configured() and lf_name:  # lastfm_name "" = skip this artist
            try:
                lf = lastfm.artist_stats(lf_name)
                if lf:
                    lf_listeners, lf_plays = lf["listeners"], lf["playcount"]
                else:
                    entry["errors"].append("lastfm: no artist by that name")
            except Exception as e:  # noqa: BLE001
                entry["errors"].append(f"lastfm: {e}")

        conn.execute(
            """INSERT INTO snapshots
                 (artist_id, captured_at, spotify_followers, spotify_popularity,
                  youtube_subs, youtube_views, instagram_followers, instagram_views,
                  lastfm_listeners, lastfm_playcount,
                  spotify_listeners, spotify_streams, spotify_tracks)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (ar["id"], now, followers, popularity, subs, views, ig_followers, ig_views,
             lf_listeners, lf_plays, sp_listeners, sp_streams, sp_tracks),
        )
        entry.update(
            spotify_listeners=sp_listeners,
            spotify_streams=sp_streams,
            spotify_followers=followers,
            spotify_popularity=popularity,
            youtube_subs=subs,
            youtube_views=views,
            instagram_followers=ig_followers,
            instagram_views=ig_views,
            lastfm_listeners=lf_listeners,
            lastfm_playcount=lf_plays,
        )
        results.append(entry)

    if usage.on_host():  # email if the Mac's daily Spotify job has stopped
        spotify_stats.check_stale([ar["spotify_id"] for ar in rows
                                   if ar["week_of"] == week_of and ar["week_of"] >= spotify_stats.FROM_WEEK])
    watched = _refresh_watchlist(conn, yt_key, now)
    conn.commit()
    conn.close()
    return {"week_of": week_of, "captured_at": now, "artists": results, "watchlist": watched}


def _refresh_watchlist(conn, yt_key, now):
    """Snapshot upcoming artists on the watch list (db.watch_list, never shown
    on the site) about once a day, so they launch with real growth history.
    Artists already published (their slug is in `artists`) are skipped: they
    get the regular snapshots. Each costs 1 YouTube unit (+1 once to find
    the channel) and 1 Instagram call."""
    published = {r["slug"] for r in conn.execute("SELECT slug FROM artists").fetchall()}
    cutoff = (datetime.now(timezone.utc) - WATCH_EVERY).isoformat()
    out = []
    for w in conn.execute("SELECT * FROM watchlist ORDER BY added_at ASC").fetchall():
        if w["slug"] in published:
            continue
        last = conn.execute("SELECT MAX(captured_at) AS m FROM watch_snapshots WHERE slug = ?",
                            (w["slug"],)).fetchone()["m"]
        if last and last > cutoff:
            continue
        entry = {"slug": w["slug"], "name": w["name"], "errors": []}
        subs = views = ig_followers = None
        channel_id = w["youtube_channel_id"]
        if yt_key and w["youtube_url"]:
            try:
                if not channel_id:
                    channel_id = channel_id_from_url(yt_key, w["youtube_url"])
                    if channel_id:
                        conn.execute("UPDATE watchlist SET youtube_channel_id = ? WHERE slug = ?",
                                     (channel_id, w["slug"]))
                if channel_id:
                    yt = _yt_channel_stats(yt_key, channel_id)
                    subs, views = yt["subs"], yt["views"]
            except Exception as e:  # noqa: BLE001
                entry["errors"].append(f"youtube: {e}")
        ig_user = instagram.username_from_url(w["instagram_url"])
        if ig_user and instagram.configured():
            try:
                # The full profile, not just the count: it saves their reels and
                # videos too, so a week can pass backend.check_ready before launch.
                ig_followers = instagram.profile(ig_user).get("followers")
            except Exception as e:  # noqa: BLE001
                entry["errors"].append(f"instagram: {e}")
        if subs is not None or views is not None or ig_followers is not None:
            conn.execute(
                "INSERT INTO watch_snapshots (slug, captured_at, youtube_subs, youtube_views, instagram_followers) "
                "VALUES (?, ?, ?, ?, ?)",
                (w["slug"], now, subs, views, ig_followers),
            )
        entry.update(youtube_subs=subs, youtube_views=views, instagram_followers=ig_followers)
        out.append(entry)
    return out


if __name__ == "__main__":
    from dotenv import load_dotenv

    load_dotenv()
    db.init_db()
    with usage.scheduled():  # live calls are only allowed inside this
        out = refresh_week()
    print(f"Snapshot taken at {out['captured_at']} for week {out['week_of']}:")
    for a in out["artists"]:
        line = (
            f"  {a['name']:<12} sp_listeners={a['spotify_listeners']} "
            f"sp_followers={a['spotify_followers']} subs={a['youtube_subs']} "
            f"lastfm={a['lastfm_playcount']}"
        )
        if a["errors"]:
            line += f"  !! {'; '.join(a['errors'])}"
        print(line)
    for w in out.get("watchlist") or []:
        line = f"  watch: {w['name']:<12} views={w['youtube_views']} ig={w['instagram_followers']}"
        if w["errors"]:
            line += f"  !! {'; '.join(w['errors'])}"
        print(line)
