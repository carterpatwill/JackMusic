"""The scout summary on each homepage artist screen: the numbers a label /
A&R person looks at first. Built only from data the scheduled refresh
already saved (snapshots and the saved Instagram profile); never calls an
API.

    growth      % change in Instagram followers and YouTube views over the
                last 30 days (7 until there's a month of history; until
                then, whatever history there is), with the real span in days.
                Includes snapshots from before the artist was featured, when
                they were on the watch list (backend/watch.py).
    breakout    a Reel from the last 30 days with 10x+ their usual views
                (the median of their other Reels from the last 90 days) AND
                at least 2x their follower count: rare on purpose
                (frequent posters have tiny medians, so 10x alone fires
                for almost everyone)
    best_reel   their most-viewed Reel of the last 30 days (else 90)
"""

from datetime import datetime, timedelta, timezone
from statistics import median

from . import db, instagram

SETTLE_DAYS = 2        # posts younger than this are still collecting views/likes
BREAKOUT_X = 10.0
BREAKOUT_VS_FOLLOWERS = 2.0
BREAKOUT_MIN_OTHERS = 4


def _when(s):
    """A saved timestamp ("2026-12-09T08:30:07+00:00", "+0000", or a bare
    date) as an aware datetime; None if unreadable."""
    if not s:
        return None
    s = str(s)
    if len(s) >= 5 and s[-5] in "+-" and s[-3] != ":":  # +0000 -> +00:00
        s = s[:-2] + ":" + s[-2:]
    try:
        d = datetime.fromisoformat(s)
    except ValueError:
        try:
            d = datetime.strptime(s[:10], "%Y-%m-%d")
        except ValueError:
            return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def _growth(snaps, field, now):
    pts = [(_when(s["captured_at"]), s[field]) for s in snaps if s.get(field) is not None]
    pts = [p for p in pts if p[0]]
    if len(pts) < 2:
        return None
    last_t, last_v = pts[-1]
    base = None
    for days in (30, 7):
        older = [p for p in pts if p[0] <= last_t - timedelta(days=days)]
        if older:
            base = older[-1]
            break
    if base is None:
        base = pts[0]
    span = (last_t - base[0]).total_seconds() / 86400
    if span < 1 or not base[1]:
        return None
    return {"pct": round((last_v - base[1]) / base[1] * 100, 1), "days": int(round(span))}


def artist_scout(a, now=None):
    now = now or datetime.now(timezone.utc)
    out = {"ig_growth": None, "yt_growth": None, "sp_growth": None, "sp_listeners": None,
           "breakout": None, "best_reel": None}

    # Plus any history from before they were featured (the watch list).
    snaps = sorted(db.watch_snapshots(a["slug"]) + db.get_snapshots(a["id"]),
                   key=lambda s: _when(s["captured_at"]) or now)
    out["ig_growth"] = _growth(snaps, "instagram_followers", now)
    out["yt_growth"] = _growth(snaps, "youtube_views", now)
    out["sp_growth"] = _growth(snaps, "spotify_listeners", now)
    sp = [s["spotify_listeners"] for s in snaps if s.get("spotify_listeners") is not None]
    out["sp_listeners"] = sp[-1] if sp else None

    user = instagram.username_from_url(a.get("instagram_url"))
    saved = db.cache_get(f"instagram:profile:{user}") if user else None
    if saved:
        followers = saved.get("followers")
        posts = []
        for p in saved.get("posts") or []:
            t = _when(p.get("timestamp"))
            if t:
                posts.append((t, p))
        posts.sort(key=lambda x: x[0])

        reels = [(t, p) for t, p in posts if p.get("type") == "reel" and p.get("views") is not None]
        last30 = [(t, p) for t, p in reels if now - t <= timedelta(days=30)]
        last90 = [(t, p) for t, p in reels if now - t <= timedelta(days=90)]
        pool = last30 or last90
        if pool:
            t, best = max(pool, key=lambda x: x[1]["views"])
            out["best_reel"] = {"views": best["views"], "url": best.get("url"),
                                "date": t.date().isoformat(), "days": 30 if last30 else 90}
        # Breakout: the best settled Reel of the last 30 days vs. the median
        # of their other settled Reels from the last 90.
        cand = [(t, p) for t, p in last30 if now - t >= timedelta(days=SETTLE_DAYS)]
        if cand:
            t, top = max(cand, key=lambda x: x[1]["views"])
            others = [p["views"] for tt, p in last90 if p is not top and now - tt >= timedelta(days=SETTLE_DAYS)]
            if len(others) >= BREAKOUT_MIN_OTHERS and median(others) > 0:
                x = top["views"] / median(others)
                if x >= BREAKOUT_X and followers and top["views"] >= BREAKOUT_VS_FOLLOWERS * followers:
                    out["breakout"] = {"x": round(x), "views": top["views"], "url": top.get("url"),
                                       "date": t.date().isoformat()}

    return out


def week_scout(week_of=None):
    """{slug: scout numbers} for one week's artists (this week by default)."""
    week_of = week_of or db.latest_week()
    out = {}
    for a in db.week_artists(week_of):
        full = db.get_artist(a["slug"]) or a
        out[a["slug"]] = artist_scout({**full, "id": a["id"]})
    return out
