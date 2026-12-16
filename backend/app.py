"""FastAPI app: serves the static front-end and a small JSON API.

Run:  uvicorn backend.app:app --reload   (or: python -m backend.app)

Endpoints
    GET  /                 -> the site (frontend/index.html)
    GET  /api/artists      -> current week's artists + real stats/trend
    GET  /api/weeks        -> list of available weeks (for the archive)
    POST /api/refresh      -> fetch live stats, store a snapshot (admin-only)
    GET  /api/artist/{slug}/history -> data for the profile charts
    POST /api/subscribe    -> add an email to the Kit newsletter list
    POST /api/signup, /api/login, /api/logout, GET /api/me -> play accounts
    GET/POST /api/play     -> this week's play-money split (see play.py)
    GET  /api/portfolio, /api/leaderboard; POST/DELETE /api/account

The refresh endpoint is protected by ADMIN_TOKEN so random visitors can't
trigger API calls. Set it in .env; if unset, refresh is allowed from
localhost only (fine for local dev).
"""

import os
import threading
import time
from datetime import datetime, timezone
from typing import Optional

from fastapi import BackgroundTasks, Cookie, FastAPI, Header, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # dotenv optional at runtime
    pass

from . import db, history, names, newsletter, play, refresh, spotify, usage

ROOT = os.path.dirname(os.path.dirname(__file__))
FRONTEND = os.path.join(ROOT, "frontend")
ASSETS = os.path.join(ROOT, "assets")

app = FastAPI(title="Quigley Discovery")


@app.middleware("http")
async def revalidate_static(request: Request, call_next):
    """Make browsers re-check pages, scripts and styles on every load (they
    still get a fast 304 when nothing changed), so edits show up without a
    hard refresh."""
    response = await call_next(request)
    path = request.url.path
    if not path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-cache"
    elif request.method == "GET" and response.status_code == 200 and _BROWSER_KEEPS(path):
        # Saved data that changes a few times a day: browsers may keep it
        # for 5 minutes (same as the server's own memory, _memo).
        response.headers["Cache-Control"] = f"public, max-age={MEMO_SECONDS}"
    return response


# Slow-to-build answers made from saved data (the cover wall, background
# videos, each artist's reels) are kept in memory for a few minutes, so most
# visits skip the database round-trips. Never anything per-user.
MEMO_SECONDS = 300
_memo_store = {}


def _memo(fn):
    import functools

    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        key = (fn.__name__, args, tuple(sorted(kwargs.items())))
        hit = _memo_store.get(key)
        if hit and time.time() - hit[0] < MEMO_SECONDS:
            return hit[1]
        out = fn(*args, **kwargs)
        _memo_store[key] = (time.time(), out)
        return out
    return wrapper


def _BROWSER_KEEPS(path):
    return path in ("/api/covers", "/api/bg-videos", "/api/scout") or (
        path.startswith("/api/artist/") and path.endswith("/top-reels"))

db.init_db()

# Stats refresh: ONLY the server's own clock starts it (_refresh_timer, a
# snapshot when the newest one is REFRESH_EVERY old), or the admin-token
# POST /api/refresh. Visits and page loads never call YouTube / Instagram /
# Spotify; they serve the saved copies (see usage.scheduled()). So however
# much traffic the site gets, it's at most one refresh every 4 hours.
# (Render's free server sleeps when idle, so quiet nights have fewer points.)
_refresh_lock = threading.Lock()
_last_refresh = float("-inf")
MIN_REFRESH_GAP = 30 * 60  # even with the token, at most one refresh per 30 min
REFRESH_EVERY_HOURS = 4
TIMER_CHECK_EVERY = 15 * 60  # the timer looks at the clock every 15 minutes


def scheduled_refresh():
    """Take a snapshot (this week's artists + past artists due one), then
    re-fill the profile chart caches for this week's artists. Live API calls
    are allowed only inside this function."""
    from . import usage

    with usage.scheduled():
        # Chart caches first (they only re-fetch what has expired: YouTube
        # 6h, Instagram 12h, Spotify 24h), so the snapshot can read Reel
        # views from a fresh saved Instagram profile instead of fetching.
        warmed = 0
        for a in db.get_artists_for_week():
            try:
                history.artist_history(a["slug"])
                warmed += 1
            except Exception as e:  # noqa: BLE001 - one artist shouldn't stop the rest
                print(f"Chart cache for {a['slug']} skipped: {type(e).__name__}")
        result = refresh.refresh_week()
        result["charts_warmed"] = warmed
        try:  # song previews for the profile record players (iTunes, daily)
            from . import previews

            conn = db.connect()
            all_artists = [dict(r) for r in conn.execute("SELECT * FROM artists").fetchall()]
            conn.close()
            result["previews_fetched"] = previews.refresh_due(all_artists, db.latest_week())
        except Exception as e:  # noqa: BLE001
            print(f"Song previews skipped: {type(e).__name__}")
    return result


def _newest_snapshot_age_hours():
    from datetime import datetime, timezone

    conn = db.connect()
    row = conn.execute(
        "SELECT MAX(s.captured_at) AS last FROM snapshots s "
        "JOIN artists a ON a.id = s.artist_id WHERE a.week_of = ?",
        (db.latest_week(),),
    ).fetchone()
    conn.close()
    last = row["last"] if row else None
    if not last:
        return None
    t = datetime.fromisoformat(last)
    if not t.tzinfo:
        t = t.replace(tzinfo=timezone.utc)
    return (datetime.now(timezone.utc) - t).total_seconds() / 3600


def _refresh_timer():
    """Runs for as long as the server is up: every TIMER_CHECK_EVERY it checks
    the clock and takes a snapshot only if the newest one is at least
    REFRESH_EVERY_HOURS old. Traffic has no effect on how often this runs."""
    while True:
        try:
            age = _newest_snapshot_age_hours()
            if (age is None or age >= REFRESH_EVERY_HOURS) and _refresh_lock.acquire(blocking=False):
                try:
                    out = scheduled_refresh()
                    print(f"Timer: snapshot taken at {out.get('captured_at')}.")
                finally:
                    _refresh_lock.release()
        except Exception as e:  # noqa: BLE001 - never let the timer die
            print(f"Timer: refresh skipped ({type(e).__name__}).")
        time.sleep(TIMER_CHECK_EVERY)


@app.on_event("startup")
def _start_refresh_timer():
    # Only where live calls are allowed at all (the host, or LIVE_APIS=1).
    if os.environ.get("RENDER") or os.environ.get("LIVE_APIS", "").strip() == "1":
        threading.Thread(target=_refresh_timer, daemon=True).start()


@app.get("/")
def index():
    return FileResponse(os.path.join(FRONTEND, "index.html"))


@app.get("/api/artists")
def api_artists(week: Optional[str] = None):
    week_of = None if (week in (None, "", "latest")) else week
    return {
        "week_of": week_of or db.latest_week(),
        "artists": db.get_artists_for_week(week_of),
    }


@app.get("/api/weeks")
def api_weeks():
    return {"weeks": db.get_weeks()}


@app.get("/api/trends")
def api_trends(week: Optional[str] = None):
    """Every artist's YouTube views over time (saved snapshots only)."""
    week_of = None if (week in (None, "", "latest")) else week
    return db.get_week_trends(week_of)


@app.get("/api/artist/{slug}")
def api_artist(slug: str):
    """The artist's homepage blurb and latest stats (with the real
    week-over-week trend), so profile pages show the same text and numbers
    as the homepage without copying them into each page."""
    a = db.get_artist(slug)
    if not a:
        raise HTTPException(status_code=404, detail="Unknown artist.")
    stats = next(
        (x["stats"] for x in db.get_artists_for_week(a["week_of"]) if x["slug"] == slug),
        None,
    )
    # How far the artist's Q dollar price has moved since their week opened
    # (the same number as the Q Dollars market board; saved snapshots only).
    q_pct = None
    try:
        row = next((x for x in play.market(a["week_of"])["artists"] if x["slug"] == slug), None)
        q_pct = row["week_pct"] if row else None
    except Exception:  # noqa: BLE001
        pass
    return {"slug": a["slug"], "name": a["name"], "week_of": a["week_of"],
            "bio": a.get("bio") or "", "stats": stats, "q_pct": q_pct}


@app.get("/api/artist/{slug}/top-reels")
@_memo
def api_top_reels(slug: str):
    """The 5 reels in the artist's homepage phone: the hand-picked music reels
    in seed.MUSIC_REELS (most viewed first), else their 5 most-viewed reels.
    From the profile the scheduled refresh already saved (no API calls)."""
    a = db.get_artist(slug)
    if not a:
        raise HTTPException(status_code=404, detail="Unknown artist.")
    from . import instagram, seed

    user = instagram.username_from_url(a.get("instagram_url"))
    saved = db.cache_get(f"instagram:profile:{user}") if user else None
    # + "picked": hand-picked reels older than the saved latest posts.
    posts = [p for p in ((saved or {}).get("posts") or []) + ((saved or {}).get("picked") or []) if p.get("url")]
    code_of = lambda p: p["url"].rstrip("/").split("/")[-1]
    picked = getattr(seed, "MUSIC_REELS", {}).get(slug)
    if picked:
        by_code = {code_of(p): p for p in posts}
        reels = [by_code.get(c) or {"url": f"https://www.instagram.com/reel/{c}/", "views": 0} for c in picked]
        # A pick with no saved video file would show Instagram's clunky
        # player, so it gives its spot to the artist's most-viewed reel that
        # has one (ICXN's picks fell behind his ~10 posts a day). The pick
        # comes back on its own once a refresh saves its video.
        spare = sorted((p for p in posts if p.get("type") == "reel" and p.get("video")
                        and code_of(p) not in picked), key=lambda p: -(p.get("views") or 0))
        reels = [p if p.get("video") else (spare.pop(0) if spare else p) for p in reels]
        # Fewer than 5 picks: their most-viewed reels with a video fill the rest.
        reels += spare[:max(0, 5 - len(reels))]
    else:
        reels = [p for p in posts if p.get("type") == "reel" and p.get("views")]
    reels.sort(key=lambda p: -(p.get("views") or 0))
    first = getattr(seed, "FIRST_REELS", {}).get(slug)
    if first:  # the owner's favorite goes first
        reels.sort(key=lambda p: 0 if code_of(p) == first else 1)
    out = []
    for i, p in enumerate(reels[:5], 1):
        url = p["url"] if p["url"].endswith("/") else p["url"] + "/"
        out.append({"rank": i, "url": url, "embed": url + "embed",
                    "views": p.get("views") or 0, "caption": p.get("caption") or "",
                    "posted": (p.get("timestamp") or "")[:10],
                    # The saved video file (plays with one tap, can autoplay);
                    # Instagram's links expire, so pages fall back to the embed.
                    "video": p.get("video"), "thumb": p.get("thumb")})
    return {"username": user, "reels": out}


@app.get("/api/artist/{slug}/hero-reel")
def api_hero_reel(slug: str, code: Optional[str] = None):
    """The video to play behind a profile's top section: the hand-picked reel
    (?code=<post code>) if its video link is saved, else the most-viewed reel
    that has one. From the saved Instagram profile only (no API calls).
    {"video": None} when there's nothing to play."""
    a = db.get_artist(slug)
    if not a:
        raise HTTPException(status_code=404, detail="Unknown artist.")
    from . import instagram

    user = instagram.username_from_url(a.get("instagram_url"))
    saved = db.cache_get(f"instagram:profile:{user}") if user else None
    posts = [p for p in ((saved or {}).get("posts") or []) + ((saved or {}).get("picked") or []) if p.get("video")]
    pick = None
    if code:
        pick = next((p for p in posts if f"/{code}/" in (p.get("url") or "")), None)
    if not pick:
        reels = sorted((p for p in posts if p.get("type") == "reel"), key=lambda p: -(p.get("views") or 0))
        pick = reels[0] if reels else None
    if not pick:
        return {"video": None}
    return {"video": pick["video"], "thumb": pick.get("thumb"), "url": pick.get("url"), "username": user}


def _bg_videos(artist):
    """[{id, title}] for one artist: seed.BG_VIDEOS if hand-picked, else their
    most-viewed uploads titled as a music video from the last 18 months."""
    import re
    from datetime import datetime, timedelta, timezone

    from . import seed

    ch = artist.get("youtube_channel_id")
    saved = [v for v in ((db.cache_get(f"youtube:videos:{ch}") if ch else None) or []) if v.get("id")]
    title = {v["id"]: v.get("title") or "" for v in saved}
    picked = getattr(seed, "BG_VIDEOS", {}).get(artist["slug"])
    if picked:
        return [{"id": i, "title": title.get(i, "")} for i in picked]
    is_mv = re.compile(r"official (music )?video|music video", re.I)
    since = (datetime.now(timezone.utc) - timedelta(days=548)).strftime("%Y-%m-%d")
    vids = [v for v in saved if is_mv.search(v.get("title") or "") and "#" not in (v.get("title") or "") and (v.get("published") or "") >= since]
    vids.sort(key=lambda v: -(v.get("views") or 0))
    return [{"id": v["id"], "title": v.get("title") or ""} for v in vids[:3]]


@app.get("/api/bg-videos")
@_memo
def api_bg_videos(artist: Optional[str] = None):
    """Music videos to show behind sections (bg-video.js): this week's
    artists, or ?artist=<slug> for one artist's profile. Saved YouTube data
    only (no API calls)."""
    if artist:
        a = db.get_artist(artist)
        if not a:
            raise HTTPException(status_code=404, detail="Unknown artist.")
        rows = [a]
    else:
        rows = [db.get_artist(a["slug"]) or a for a in db.get_artists_for_week()]
    out = []
    for a in rows:
        vids = _bg_videos(a)
        if vids:
            out.append({"slug": a["slug"], "name": a["name"], "videos": vids})
    return {"artists": out}


@app.get("/api/artist/{slug}/tracks")
def api_tracks(slug: str):
    """Songs for the profile record player: up to 10 with album art and a
    30-second preview (saved iTunes data; no API calls here)."""
    from . import previews

    if not db.get_artist(slug):
        raise HTTPException(status_code=404, detail="Unknown artist.")
    return {"tracks": previews.saved(slug)}


@app.get("/api/scout")
@_memo
def api_scout(week: Optional[str] = None):
    """The scout summary on the homepage artist screens (backend/scout.py):
    growth, engagement, releases, breakout, best reel. Saved data only."""
    from . import scout

    return {"artists": scout.week_scout(week)}


@app.get("/api/covers")
@_memo
def api_covers(artist: Optional[str] = None, all: bool = False):
    """Album / single covers for the moving strips, from the Spotify data the
    scheduled refresh already saved (no API calls here). Homepage: up to 8
    newest releases per artist, this week's artists first, mixed so one
    artist doesn't fill a whole row. ?artist=<slug>: every release of that
    one artist (their profile page). ?all=1 (the homepage's cover wall): a
    lighter pick, COVER_WALL_MAX in all: per artist, the songs on their
    profile's record player first, then their newest; up to 8 for this
    week's artists, 4 for earlier weeks'."""
    if artist:
        a = db.get_artist(artist)
        if not a:
            raise HTTPException(status_code=404, detail="Unknown artist.")
        saved = db.cache_get(f"spotify:artist:{a['spotify_id']}") if a.get("spotify_id") else None
        return {"covers": [{
            "artist": a["name"], "profile_href": a.get("profile_href") or "",
            "name": x.get("name"), "image": x["image"], "url": x.get("url") or "",
        } for x in ((saved or {}).get("albums") or []) if x.get("image")]}
    per_artist = []
    for n_week, week in enumerate(db.get_weeks()):
        for a in db.week_artists(week):
            sid = db.get_spotify_id(a["slug"])
            saved = db.cache_get(f"spotify:artist:{sid}") if sid else None
            albums = [x for x in ((saved or {}).get("albums") or []) if x.get("image")]
            if all:
                albums = _wall_pick(a["slug"], albums, 8 if n_week == 0 else 4)
            else:
                albums = albums[:8]
            if albums:
                per_artist.append([{
                    "artist": a["name"], "profile_href": a["profile_href"] or "",
                    "name": x.get("name"), "image": x["image"], "url": x.get("url") or "",
                } for x in albums])
    covers = []
    for i in range(max((len(x) for x in per_artist), default=0)):
        covers += [x[i] for x in per_artist if i < len(x)]
    if all:
        covers = covers[:COVER_WALL_MAX]
    return {"covers": covers}


COVER_WALL_MAX = 72


def _wall_pick(slug, albums, n):
    """An artist's covers for the homepage wall: the releases holding the
    songs on their profile's record player (in that order), then newest."""
    import re
    from . import previews

    featured = []
    for t in previews.saved(slug)[:6]:
        for name in (re.sub(r"\s+-\s+(single|ep)$", "", t.get("album") or "", flags=re.I), t.get("title")):
            k = previews.norm(name)
            if k and k not in featured:
                featured.append(k)
    rank = lambda x: featured.index(previews.norm(x.get("name"))) if previews.norm(x.get("name")) in featured else len(featured)
    albums = sorted(albums, key=lambda x: x.get("release_date") or "", reverse=True)
    return sorted(albums, key=rank)[:n]


@app.get("/api/artist/{slug}/spotify")
def api_artist_spotify(slug: str):
    """Artist image + discography (album/single list with art + release dates)
    pulled live from Spotify. Cached server-side for an hour."""
    spotify_id = db.get_spotify_id(slug)
    if not spotify_id:
        raise HTTPException(status_code=404, detail="Unknown artist.")
    try:
        return spotify.artist_detail(spotify_id)
    except spotify.SpotifyError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"Spotify fetch failed: {e}")


@app.get("/api/artist/{slug}/history")
def api_artist_history(slug: str):
    """Everything the profile's "Explore the Data" charts need: YouTube upload
    history (publish date + current views per video), Spotify release dates,
    and our stored stats snapshots over time."""
    data = history.artist_history(slug)
    if data is None:
        raise HTTPException(status_code=404, detail="Unknown artist.")
    return data


def _authorized(request: Request, token: Optional[str]) -> bool:
    import hmac

    admin = os.environ.get("ADMIN_TOKEN")
    if admin:
        return bool(token) and hmac.compare_digest(token, admin)
    if os.environ.get("RENDER"):
        return False  # on the host the token is required, full stop
    # Local, no token configured -> allow localhost only.
    client = request.client.host if request.client else ""
    return client in ("127.0.0.1", "::1", "localhost")


@app.post("/api/refresh")
def api_refresh(request: Request, x_admin_token: Optional[str] = Header(default=None)):
    """The scheduled job's endpoint (every 4 hours). Token-only."""
    global _last_refresh
    if not _authorized(request, x_admin_token):
        raise HTTPException(status_code=401, detail="Not authorized to refresh.")
    if not _refresh_lock.acquire(blocking=False):
        raise HTTPException(status_code=409, detail="A refresh is already running.")
    try:
        if time.monotonic() - _last_refresh < MIN_REFRESH_GAP:
            raise HTTPException(status_code=429, detail="Refreshed less than 30 minutes ago.")
        _last_refresh = time.monotonic()
        result = scheduled_refresh()
    except refresh.RefreshError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"Fetch failed: {type(e).__name__}")
    finally:
        _refresh_lock.release()
    return JSONResponse(result)


class SubscribeIn(BaseModel):
    email: str


@app.post("/api/subscribe")
def api_subscribe(payload: SubscribeIn, background: BackgroundTasks):
    email = (payload.email or "").strip()
    if "@" not in email or "." not in email:
        raise HTTPException(status_code=400, detail="Please enter a valid email.")
    # Local copy first (a backup; Render's free disk is wiped on redeploy).
    created = db.add_subscriber(email)
    # Kit holds the real mailing list. Skipped if KIT_API_KEY isn't set.
    if newsletter.configured():
        try:
            newsletter.subscribe(email)
        except newsletter.NewsletterError as e:
            print(f"Kit signup failed: {e}")
            raise HTTPException(
                status_code=502,
                detail="Couldn't add you to the list right now. Please try again in a minute.",
            )
    # Email the site owner about the signup, after the response is sent.
    if newsletter.notify_configured():
        background.add_task(newsletter.notify_new_subscriber, email)
    return {"ok": True, "created": created}


# ------------------------------------------------ accounts + play money --
# Play money only: no cash value, no payments, no withdrawals, no prizes.
SESSION_COOKIE = "qd_session"


def _set_session(response: Response, user_id: int):
    response.set_cookie(
        SESSION_COOKIE, play.new_session(user_id),
        max_age=play.SESSION_DAYS * 86400, httponly=True, samesite="lax",
        secure=bool(os.environ.get("RENDER")), path="/",
    )


def _current_user(token: Optional[str]):
    return play.user_for_token(token)


def _require_user(token: Optional[str]):
    user = _current_user(token)
    if not user:
        raise HTTPException(status_code=401, detail="Please log in first.")
    return user


class SignupIn(BaseModel):
    email: str
    password: str
    display_name: str
    subscribe: bool = False  # the "email me updates" box (unticked by default)


def _subscribe_in_background(email):
    """Add a new account's email to the Kit list (and tell the owner), the
    same as /api/subscribe, but after the sign-up response is sent: a Kit
    hiccup must never block someone from making an account."""
    if newsletter.configured():
        try:
            newsletter.subscribe(email)
        except newsletter.NewsletterError as e:
            print(f"Kit signup (from account) failed: {e}")
            return
    if newsletter.notify_configured():
        newsletter.notify_new_subscriber(email)


class LoginIn(BaseModel):
    email: str
    password: str


@app.post("/api/signup")
def api_signup(payload: SignupIn, request: Request, response: Response,
               background: BackgroundTasks):
    ip = request.client.host if request.client else "?"
    if play.too_many_failures("ip:" + ip):
        raise HTTPException(status_code=429, detail="Too many tries. Please wait a few minutes.")
    email = play.clean_email(payload.email)
    name = play.clean_name(payload.display_name)
    if not email:
        raise HTTPException(status_code=400, detail="Please enter a valid email.")
    if not name:
        raise HTTPException(status_code=400, detail="Display name: 2 to 24 letters, numbers, spaces, dots, dashes or underscores.")
    problem = names.name_problem(name, db.all_artist_names())
    if problem:
        print(f"Display name refused ({problem}).")
        raise HTTPException(status_code=400, detail="That display name isn't allowed. Try another.")
    if not (8 <= len(payload.password) <= 200):
        raise HTTPException(status_code=400, detail="Password needs at least 8 characters.")
    result = db.create_user(email, name, play.name_key(name), play.hash_password(payload.password))
    if result == "email":
        play.note_failure("ip:" + ip)
        raise HTTPException(status_code=409, detail="That email already has an account. Try logging in.")
    if result == "name":
        raise HTTPException(status_code=409, detail="That display name is taken. Try another.")
    _set_session(response, result)
    if payload.subscribe:
        if db.add_subscriber(email):  # only new subscribers go to Kit / the owner email
            background.add_task(_subscribe_in_background, email)
    return {"ok": True, "subscribed": payload.subscribe}


@app.post("/api/login")
def api_login(payload: LoginIn, request: Request, response: Response):
    ip = request.client.host if request.client else "?"
    email = play.clean_email(payload.email) or ""
    if play.too_many_failures("ip:" + ip, "email:" + email):
        raise HTTPException(status_code=429, detail="Too many tries. Please wait a few minutes.")
    user = db.get_user_by_email(email) if email else None
    if not user or not play.check_password(payload.password, user["password_hash"]):
        play.note_failure("ip:" + ip, "email:" + email)
        raise HTTPException(status_code=401, detail="Wrong email or password.")
    _set_session(response, user["id"])
    return {"ok": True}


@app.post("/api/logout")
def api_logout(response: Response, qd_session: Optional[str] = Cookie(default=None)):
    play.end_session(qd_session)
    response.delete_cookie(SESSION_COOKIE, path="/")
    return {"ok": True}


@app.get("/api/me")
def api_me(qd_session: Optional[str] = Cookie(default=None)):
    return {"user": play.public_user(_current_user(qd_session))}


@app.get("/api/play")
def api_play(qd_session: Optional[str] = Cookie(default=None)):
    return play.week_state(_current_user(qd_session))


class PlayIn(BaseModel):
    stakes: dict


@app.post("/api/play")
def api_play_set(payload: PlayIn, qd_session: Optional[str] = Cookie(default=None)):
    user = _require_user(qd_session)
    week = db.latest_week()
    if play.is_locked(week):
        raise HTTPException(status_code=409, detail="This week's picks are locked. New artists and a fresh $10Q next week.")
    confirmed = bool(db.confirmed_at(user["id"], week))
    artists = db.week_artists(week)
    try:
        stakes = play.validate_stakes(payload.stakes, artists)
        current = {i["artist_id"]: i["amount"] for i in db.all_investments(user["id"]) if i["week_of"] == week}
        play.check_unlocks(payload.stakes, artists, current, db.ig_unlocked_slugs(user["id"]))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    if confirmed:
        # Confirmed picks are final, but Q dollars you haven't used can still
        # go into artists you haven't picked yet (they start growing now).
        for artist_id, amount in current.items():
            if amount > 0 and stakes.get(artist_id, 0) != amount:
                raise HTTPException(status_code=409, detail="Picks you've confirmed can't change. You can still put your leftover Q dollars into other artists.")
    db.set_week_investments(user["id"], week, stakes,
                            new_started=datetime.now(timezone.utc).isoformat() if confirmed else None)
    return play.week_state(user, week)


class IgClickIn(BaseModel):
    slug: str
    visitor: Optional[str] = None
    source: Optional[str] = None


@app.post("/api/ig-click")
def api_ig_click(payload: IgClickIn, qd_session: Optional[str] = Cookie(default=None)):
    """A visitor clicked an artist's Instagram link on the site. Saved for the
    engagement counts, and (when logged in) it unlocks that artist's stake box.
    No Instagram API call."""
    user = _current_user(qd_session)
    if not db.record_ig_click(payload.slug, user["id"] if user else None, payload.visitor, payload.source):
        raise HTTPException(status_code=404, detail="Unknown artist.")
    return {"ok": True, "unlocked": sorted(db.ig_unlocked_slugs(user["id"])) if user else []}


@app.get("/api/usage")
def api_usage(request: Request, x_admin_token: Optional[str] = Header(default=None)):
    """How much of each API's quota the site has used (YouTube per day,
    Instagram per hour) and whether anything is paused. Admin only."""
    if not _authorized(request, x_admin_token):
        raise HTTPException(status_code=401, detail="Not authorized.")
    return usage.status()


@app.get("/api/ig-clicks")
def api_ig_clicks(request: Request, week: Optional[str] = None,
                  x_admin_token: Optional[str] = Header(default=None)):
    """Instagram clicks from the site per artist for a week (default: this
    week): total clicks, different people, logged-in players. Admin only."""
    if not _authorized(request, x_admin_token):
        raise HTTPException(status_code=401, detail="Not authorized.")
    wk = week or db.latest_week()
    return {"week_of": wk, "artists": db.ig_click_counts(wk)}


@app.post("/api/play/confirm")
def api_play_confirm(qd_session: Optional[str] = Cookie(default=None)):
    """Lock in this week's picks early. Picks nobody confirms still count at
    the Monday lock; confirmed ones simply can't be changed any more."""
    user = _require_user(qd_session)
    week = db.latest_week()
    if play.is_locked(week):
        raise HTTPException(status_code=409, detail="This week's picks are already locked.")
    state = play.week_state(user, week)
    if not state["spent"]:
        raise HTTPException(status_code=400, detail="Pick at least one artist first.")
    db.confirm_week(user["id"], week)
    return play.week_state(user, week)


@app.get("/api/portfolio")
def api_portfolio(qd_session: Optional[str] = Cookie(default=None)):
    return play.portfolio(_require_user(qd_session))


@app.get("/api/portfolio/history")
def api_portfolio_history(artist: Optional[str] = None,
                          qd_session: Optional[str] = Cookie(default=None)):
    """Your Q$ over time; ?artist=<slug> for just your pick in that artist."""
    user = _require_user(qd_session)
    artist_id = None
    if artist:
        a = db.get_artist(artist)
        if not a:
            raise HTTPException(status_code=404, detail="Unknown artist.")
        artist_id = a["id"]
    return play.portfolio_history(user, artist_id=artist_id)


@app.get("/api/market")
def api_market():
    """The Q Dollars market board: this week's artists as stocks (price,
    today's and the week's change, a price at every snapshot) and the QD
    Index. Saved snapshots only, no API calls."""
    return play.market()


@app.get("/api/market/all-time")
def api_market_all_time():
    """Every artist ever featured, ranked by how far they've grown since
    their own drop day ($1.00Q then). Saved snapshots only, no API calls."""
    return play.all_time()


@app.get("/api/leaderboard")
def api_leaderboard():
    return {"leaders": play.leaderboard()}


class AccountIn(BaseModel):
    on_leaderboard: bool


@app.post("/api/account")
def api_account(payload: AccountIn, qd_session: Optional[str] = Cookie(default=None)):
    user = _require_user(qd_session)
    db.set_on_leaderboard(user["id"], payload.on_leaderboard)
    return {"ok": True}


class DeleteIn(BaseModel):
    password: str


@app.delete("/api/account")
def api_account_delete(payload: DeleteIn, response: Response,
                       qd_session: Optional[str] = Cookie(default=None)):
    user = _require_user(qd_session)
    if not play.check_password(payload.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Wrong password.")
    db.delete_user(user["id"])
    response.delete_cookie(SESSION_COOKIE, path="/")
    return {"ok": True}


# Static mounts (after routes so /api/* wins).
app.mount("/assets", StaticFiles(directory=ASSETS), name="assets")
app.mount("/", StaticFiles(directory=FRONTEND, html=True), name="frontend")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("backend.app:app", host="127.0.0.1", port=8000, reload=True)
