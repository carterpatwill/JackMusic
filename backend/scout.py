"""The scout summary on each homepage artist screen: the numbers a label /
A&R person looks at first. Built only from data the scheduled refresh
already saved (snapshots, the saved Instagram profile, the saved Spotify
discography); never calls an API.

    growth      % change in Instagram followers and YouTube views over the
                last 30 days (7 until there's a month of history; until
                then, whatever history there is), with the real span in days
    engagement  average likes + comments per post / followers, over the last
                12 posts that are at least 2 days old (newer ones are still
                collecting likes). None when the artist hides likes.
    releases    Spotify releases in the last 90 days + the latest one's date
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

ENGAGE_POSTS = 12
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
    out = {"ig_growth": None, "yt_growth": None, "engagement": None,
           "releases_90d": None, "latest_release": None, "breakout": None, "best_reel": None}

    snaps = db.get_snapshots(a["id"])
    out["ig_growth"] = _growth(snaps, "instagram_followers", now)
    out["yt_growth"] = _growth(snaps, "youtube_views", now)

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
        settled = [(t, p) for t, p in posts if now - t >= timedelta(days=SETTLE_DAYS)]

        recent = [p for _, p in settled[-ENGAGE_POSTS:] if p.get("likes") is not None]
        if followers and len(recent) >= 3:
            per = sum((p.get("likes") or 0) + (p.get("comments") or 0) for p in recent) / len(recent)
            out["engagement"] = round(per / followers * 100, 1)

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

    sid = db.get_spotify_id(a["slug"])
    sp = db.cache_get(f"spotify:artist:{sid}") if sid else None
    dates = sorted(d for d in (_when(x.get("release_date")) for x in ((sp or {}).get("albums") or [])) if d)
    if dates:
        out["releases_90d"] = sum(1 for d in dates if now - d <= timedelta(days=90))
        out["latest_release"] = dates[-1].date().isoformat()
    return out


def week_scout(week_of=None):
    """{slug: scout numbers} for one week's artists (this week by default)."""
    week_of = week_of or db.latest_week()
    out = {}
    for a in db.week_artists(week_of):
        full = db.get_artist(a["slug"]) or a
        out[a["slug"]] = artist_scout({**full, "id": a["id"]})
    return out
