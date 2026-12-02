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

from . import db, history, names, newsletter, play, refresh, spotify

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
    if not request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-cache"
    return response

db.init_db()

# How old the newest stats snapshot can be before the server fetches fresh
# ones when it starts. On a host that sleeps when idle (e.g. Render's free
# tier) every wake-up is a start, so stats stay current without a scheduler.
STALE_AFTER_HOURS = float(os.environ.get("STALE_AFTER_HOURS", "12"))

_refresh_lock = threading.Lock()
_last_stale_check = float("-inf")
# A visit checks the snapshot age at most this often (seconds), so busy
# traffic costs one cheap DB query every few minutes, not one per request.
STALE_CHECK_EVERY = 600


def _snapshot_if_stale():
    """Take a stats snapshot if the newest one is older than STALE_AFTER_HOURS.
    The lock stops a startup refresh and a visit-triggered one overlapping."""
    from datetime import datetime, timedelta, timezone

    if not _refresh_lock.acquire(blocking=False):
        return
    try:
        conn = db.connect()
        row = conn.execute(
            "SELECT MAX(s.captured_at) AS last FROM snapshots s "
            "JOIN artists a ON a.id = s.artist_id WHERE a.week_of = ?",
            (db.latest_week(),),
        ).fetchone()
        conn.close()
        last = row["last"] if row else None
        if not last or datetime.now(timezone.utc) - datetime.fromisoformat(last) >= timedelta(hours=STALE_AFTER_HOURS):
            refresh.refresh_week()
            print("Stale stats: snapshot taken.")
    except Exception as e:  # noqa: BLE001 - never block startup on a fetch problem
        print(f"Stats refresh skipped: {type(e).__name__}")
    finally:
        _refresh_lock.release()


def _refresh_if_stale():
    from . import usage

    if not usage.live_apis():
        print("Live API calls off on this machine: serving saved data only.")
        return

    _snapshot_if_stale()
    # Warm the chart caches (YouTube/Instagram/Spotify) so the first visitor
    # to a profile doesn't wait on those APIs. Only on the host (Render sets
    # RENDER): locally, --reload restarts would burn Meta's small hourly quota.
    if not (os.environ.get("RENDER") or os.environ.get("WARM_CACHES")):
        return
    try:
        for a in db.get_artists_for_week():
            history.artist_history(a["slug"])
        print("Startup: profile chart data cached.")
    except Exception as e:  # noqa: BLE001
        print(f"Startup chart warm-up skipped: {type(e).__name__}")


def _refresh_on_visit():
    """The server only restarts when the host puts it to sleep, and a site
    that keeps getting visits may never sleep. So visits also check the
    snapshot age (throttled) and refresh in the background when it's stale."""
    global _last_stale_check
    from . import usage

    now = time.monotonic()
    if now - _last_stale_check < STALE_CHECK_EVERY or not usage.live_apis():
        return
    _last_stale_check = now
    threading.Thread(target=_snapshot_if_stale, daemon=True).start()


@app.on_event("startup")
def _startup_refresh():
    # Run in the background so the site starts serving immediately.
    threading.Thread(target=_refresh_if_stale, daemon=True).start()


@app.get("/")
def index():
    return FileResponse(os.path.join(FRONTEND, "index.html"))


@app.get("/api/artists")
def api_artists(week: Optional[str] = None):
    _refresh_on_visit()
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
    return {"slug": a["slug"], "name": a["name"], "week_of": a["week_of"],
            "bio": a.get("bio") or "", "stats": stats}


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
    admin = os.environ.get("ADMIN_TOKEN")
    if admin:
        return token == admin
    # No token configured -> allow localhost only.
    client = request.client.host if request.client else ""
    return client in ("127.0.0.1", "::1", "localhost")


@app.post("/api/refresh")
def api_refresh(request: Request, x_admin_token: Optional[str] = Header(default=None)):
    if not _authorized(request, x_admin_token):
        raise HTTPException(status_code=401, detail="Not authorized to refresh.")
    try:
        result = refresh.refresh_week()
    except refresh.RefreshError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"Fetch failed: {e}")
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
        raise HTTPException(status_code=409, detail="This week's picks are locked. New artists and a fresh Q$10 next week.")
    if db.confirmed_at(user["id"], week):
        raise HTTPException(status_code=409, detail="You've confirmed your picks for this week, so they can't change.")
    try:
        stakes = play.validate_stakes(payload.stakes, db.week_artists(week))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    db.set_week_investments(user["id"], week, stakes)
    return play.week_state(user, week)


@app.post("/api/play/confirm")
def api_play_confirm(qd_session: Optional[str] = Cookie(default=None)):
    """Lock in this week's picks early. Picks nobody confirms still count at
    the Sunday lock; confirmed ones simply can't be changed any more."""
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
