"""Instagram data via Meta's Business Discovery API (free, official).

Our own Instagram Business/Creator account (linked to a Facebook Page) looks
up another Business/Creator account by username and gets its follower count
plus recent posts: date, likes, comments, and view counts for Reels.

Env:
    IG_USER_ID       - our Instagram business account id
    IG_ACCESS_TOKEN  - a Page access token (doesn't expire)
Both are produced once by:   python -m backend.instagram --setup
(which reads META_APP_ID, META_APP_SECRET and a short-lived IG_SETUP_TOKEN
from .env; see README "Instagram data").
"""

import os
import re
import time

import requests

from . import usage

GRAPH = "https://graph.facebook.com"
TIMEOUT = 20
_TTL = 12 * 3600  # Meta allows few calls per hour for new apps; cache generously
# Hand-picked reels (seed.MUSIC_REELS / FIRST_REELS) can be older than the
# latest max_posts posts (ICXN posts ~10 reels a day), and then they'd have
# no saved video. So the fetch keeps paging back until it finds them, up to
# this many posts in all.
_PICK_DEPTH = 500

# media_url / thumbnail_url: the reel's video file and cover image, for the
# reel playing behind each profile's top section. Same call, no extra cost.
# (Instagram leaves media_url out for some posts, e.g. ones with licensed
# music, and the links expire after a while; the 12-hour refetch renews them.)
POST_FIELDS = "timestamp,like_count,comments_count,view_count,media_type,media_product_type,permalink,caption,media_url,thumbnail_url"


class InstagramError(RuntimeError):
    pass


def configured():
    return bool(os.environ.get("IG_USER_ID") and os.environ.get("IG_ACCESS_TOKEN"))


def username_from_url(url):
    m = re.search(r"instagram\.com/([A-Za-z0-9_.]+)", url or "")
    return m.group(1) if m and m.group(1) not in ("p", "reel", "reels", "stories") else None


def _graph(path, **params):
    usage.require_live("Instagram")
    if usage.is_blocked("instagram"):
        raise InstagramError("Paused after an Instagram rate limit; retrying shortly.")
    usage.note("instagram")
    params["access_token"] = os.environ["IG_ACCESS_TOKEN"]
    r = requests.get(f"{GRAPH}/{path}", params=params, timeout=TIMEOUT)
    data = r.json() if r.content else {}
    if r.status_code >= 400 or "error" in data:
        err = data.get("error") or {}
        if err.get("code") in (4, 17, 32, 613):  # rate limits: back off 15 min
            usage.block("instagram", 15 * 60)  # saved in the DB: restarts wait too
        raise InstagramError(err.get("message") or f"HTTP {r.status_code}")
    return data


def profile(username, max_posts=100):
    """{'username', 'followers', 'media_count', 'posts': [...] oldest first}.
    Posts: timestamp, likes, comments, views (Reels only, else None), type, url."""
    from . import db

    key = f"instagram:profile:{username}"
    fresh = db.cache_get(key, max_age=_TTL)
    if fresh:
        return fresh
    try:
        out = _fetch_profile(username, max_posts, _picked_codes(username))
    except (InstagramError, usage.OfflineError):
        stale = db.cache_get(key)
        if stale:
            return stale
        raise
    db.cache_put(key, out)
    return out


def _picked_codes(username):
    """Post codes hand-picked in seed.py for the artist(s) with this
    Instagram username (homepage reels + first reel)."""
    from . import db, seed

    want = set()
    picks = dict(getattr(seed, "MUSIC_REELS", {}))
    for slug, code in getattr(seed, "FIRST_REELS", {}).items():
        picks[slug] = list(picks.get(slug, [])) + [code]
    for slug, codes in picks.items():
        try:
            a = db.get_artist(slug)
        except Exception:  # noqa: BLE001 - a lookup miss just means no picks
            a = None
        if a and username_from_url(a.get("instagram_url")) == username:
            want.update(codes)
    return want


def _code(permalink):
    return (permalink or "").rstrip("/").split("/")[-1]


def _fetch_profile(username, max_posts, want=()):

    ig_user = os.environ["IG_USER_ID"]
    base = "business_discovery.username({u}){{followers_count,media_count,media{after}{{{f}}}}}"
    data = _graph(ig_user, fields=base.format(u=username, after="", f=POST_FIELDS))["business_discovery"]
    out = {
        "username": username,
        "followers": data.get("followers_count"),
        "media_count": data.get("media_count"),
        "posts": [],
    }
    media = data.get("media") or {}
    raw = list(media.get("data", []))
    seen = set()

    def older():  # the next page of older posts ([] at the end)
        nonlocal media
        after = ((media.get("paging") or {}).get("cursors") or {}).get("after")
        if not after or after in seen:
            return []
        seen.add(after)
        page = _graph(ig_user, fields=base.format(u=username, after=f".after({after})", f=POST_FIELDS))
        media = page["business_discovery"].get("media") or {}
        return media.get("data", [])

    # Page through older posts (Business Discovery pages via .after(cursor)).
    while len(raw) < max_posts:
        batch = older()
        if not batch:
            break
        raw += batch
    # Then further back only while a hand-picked reel is still missing. Those
    # go in "picked", kept apart so they don't change the stats.
    extra = []
    found = lambda: {_code(p.get("permalink")) for p in raw + extra}
    while set(want) - found() and len(raw) + len(extra) < _PICK_DEPTH:
        batch = older()
        if not batch:
            break
        extra += batch
    extra = [p for p in extra if _code(p.get("permalink")) in want]

    def post(p):
        caption = (p.get("caption") or "").strip().split("\n")[0]
        return {
            "timestamp": p.get("timestamp"),
            "likes": p.get("like_count"),
            "comments": p.get("comments_count"),
            "views": p.get("view_count"),
            "type": "reel" if p.get("media_product_type") == "REELS" else (p.get("media_type") or "").lower(),
            "url": p.get("permalink"),
            "video": p.get("media_url") if p.get("media_type") == "VIDEO" else None,
            "thumb": p.get("thumbnail_url"),
            "caption": caption[:90],
        }

    uniq = {}
    for p in raw:
        uniq[p.get("permalink") or p.get("timestamp")] = p
    out["posts"] = [post(p) for p in uniq.values()]
    out["picked"] = [post(p) for p in {p.get("permalink"): p for p in extra}.values()]
    out["posts"].sort(key=lambda p: p["timestamp"] or "")
    return out


def followers(username):
    """Just the follower count (used for stats snapshots). Reuses the count
    from a recently saved profile instead of making another call."""
    from . import db

    cached = db.cache_get(f"instagram:profile:{username}", max_age=_TTL)
    if cached and cached.get("followers") is not None:
        return cached["followers"]
    ig_user = os.environ["IG_USER_ID"]
    data = _graph(ig_user, fields=f"business_discovery.username({username}){{followers_count}}")
    return data["business_discovery"].get("followers_count")


def reel_views(username, fetch=True):
    """Total views across the artist's recent Reels (Instagram only reports
    views per Reel). Uses the saved profile when it's fresh, so a stats
    refresh doesn't add calls beyond the regular 12-hour profile fetch.
    fetch=False: only from the saved profile (None if there isn't one)."""
    if not fetch:
        from . import db

        saved = db.cache_get(f"instagram:profile:{username}", max_age=_TTL)
        posts = (saved or {}).get("posts") or []
        views = [p["views"] for p in posts if p.get("views") is not None]
        return sum(views) if views else None
    posts = profile(username).get("posts") or []
    views = [p["views"] for p in posts if p.get("views") is not None]
    return sum(views) if views else None


# ------------------------------------------------------------ one-time setup --
def _setup():
    """Exchange a short-lived Graph API Explorer token for a permanent Page
    token, find the linked Instagram account, and write both to .env."""
    from dotenv import load_dotenv

    env_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env")
    load_dotenv(env_path)
    app_id, secret, short = (os.environ.get(k, "").strip() for k in ("META_APP_ID", "META_APP_SECRET", "IG_SETUP_TOKEN"))
    if not (app_id and secret and short):
        raise SystemExit("Add META_APP_ID, META_APP_SECRET and IG_SETUP_TOKEN to .env first.")

    def get(path, **params):
        r = requests.get(f"{GRAPH}/{path}", params=params, timeout=TIMEOUT)
        d = r.json()
        if "error" in d:
            raise SystemExit(f"Meta said: {d['error'].get('message')}")
        return d

    long_user = get("oauth/access_token", grant_type="fb_exchange_token", client_id=app_id,
                    client_secret=secret, fb_exchange_token=short)["access_token"]
    pages = get("me/accounts", fields="name,access_token,instagram_business_account{id,username}",
                access_token=long_user).get("data", [])
    linked = [p for p in pages if p.get("instagram_business_account")]
    if not linked:
        names = ", ".join(p.get("name", "?") for p in pages) or "none"
        raise SystemExit(f"No Facebook Page with a linked Instagram business account was found (pages: {names}).")
    page = linked[0]
    ig = page["instagram_business_account"]

    lines = open(env_path).read().splitlines() if os.path.exists(env_path) else []
    lines = [l for l in lines if not l.startswith(("IG_USER_ID=", "IG_ACCESS_TOKEN=", "IG_SETUP_TOKEN="))]
    lines += [f"IG_USER_ID={ig['id']}", f"IG_ACCESS_TOKEN={page['access_token']}"]
    open(env_path, "w").write("\n".join(lines) + "\n")
    print(f"Connected Instagram @{ig.get('username')} (via Facebook Page '{page['name']}').")
    print("Saved IG_USER_ID and IG_ACCESS_TOKEN to .env (the short-lived setup token was removed).")


if __name__ == "__main__":
    import sys

    if "--setup" in sys.argv:
        _setup()
    else:
        from dotenv import load_dotenv

        load_dotenv()
        for u in sys.argv[1:] or ["_____arze_____"]:
            p = profile(u)
            print(u, p["followers"], "followers,", len(p["posts"]), "posts")
