"""Play-money investing: accounts and the weekly $10 game.

Play money only. It has no cash value: no payments, no withdrawals, no
prizes. Rules:

- Every account gets WEEKLY_BUDGET ($10) per week, for that week's artists.
- $1 to MAX_PER_ARTIST ($5) per artist, whole dollars. Unspent money does
  not carry over. "Index fund" = $2 in each of the five.
- Splits can be changed until the lock (end of Monday, Pacific, of the
  week; the next week's artists go up Tuesday afternoon). After that each
  stake moves with the artist's real growth, from the saved snapshots (no
  API calls), with no end date:
      youtube_pct   = % change in YouTube channel views since the lock
      instagram_pct = % change in Instagram followers since the lock
      From the week of Dec 15 2026 (SPOTIFY_FROM) also:
      listeners_pct = % change in Spotify monthly listeners
      streams_pct   = % change in all-time streams of their top songs
                      (the same songs at both ends; spotify_stats.py)
      growth        = average of those that exist (equal weights)
      value         = max(0, stake * (1 + BOOST * growth))
  refresh.py keeps snapshotting every past artist (once a day), so old
  picks keep moving. Shown on the site as "Q dollars" (Q$).
"""

import hashlib
import hmac
import os
import re
import secrets
import time
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo

    PACIFIC = ZoneInfo("America/Los_Angeles")
except Exception:  # noqa: BLE001 - no tz database: fall back to fixed PST
    PACIFIC = timezone(timedelta(hours=-8))

from . import db

WEEKLY_BUDGET = 10
MAX_PER_ARTIST = 5
INDEX_FUND_EACH = 2
SESSION_DAYS = 60
BOOST = 20  # growth multiplier: +2% real growth = +40% Q dollars (was 10 until Dec 7 2026)


# ---------------------------------------------------------------- passwords --
# PBKDF2-SHA256 (OWASP's 600k rounds): built into every Python build, unlike
# scrypt, which needs OpenSSL (macOS's system Python has LibreSSL).
PBKDF2_ROUNDS = 600_000


def hash_password(password):
    salt = os.urandom(16)
    h = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, PBKDF2_ROUNDS)
    return f"pbkdf2_sha256${PBKDF2_ROUNDS}${salt.hex()}${h.hex()}"


def check_password(password, stored):
    try:
        _, rounds, salt, want = stored.split("$")
        got = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(rounds))
        return hmac.compare_digest(got.hex(), want)
    except Exception:  # noqa: BLE001
        return False


def _token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def new_session(user_id):
    token = secrets.token_urlsafe(32)
    expires = datetime.now(timezone.utc) + timedelta(days=SESSION_DAYS)
    db.create_session(_token_hash(token), user_id, expires.isoformat())
    return token


def user_for_token(token):
    return db.get_session_user(_token_hash(token)) if token else None


def end_session(token):
    if token:
        db.delete_session(_token_hash(token))


# Failed logins per IP / email: a few tries, then wait.
_fails = defaultdict(list)
FAIL_LIMIT = 8
FAIL_WINDOW = 15 * 60


def too_many_failures(*keys):
    now = time.time()
    for k in keys:
        _fails[k] = [t for t in _fails[k] if now - t < FAIL_WINDOW]
        if len(_fails[k]) >= FAIL_LIMIT:
            return True
    return False


def note_failure(*keys):
    for k in keys:
        _fails[k].append(time.time())


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
NAME_RE = re.compile(r"^[A-Za-z0-9 ._-]{2,24}$")


def clean_email(email):
    email = (email or "").strip().lower()
    return email if EMAIL_RE.match(email) and len(email) <= 200 else None


def clean_name(name):
    name = " ".join((name or "").split())
    return name if NAME_RE.match(name) else None


def name_key(name):
    return name.lower().replace(" ", "")


# -------------------------------------------------------------- week timing --
# Drops moved from Monday to Tuesday with this week. Earlier weeks keep the
# Monday open and Sunday lock they were played with, so old picks' values
# don't change.
TUESDAY_WEEKS_FROM = "2026-12-07"


def week_start(week_of):
    """Midnight Pacific on the drop day: the Tuesday (db.drop_date), or the
    Monday key for weeks before TUESDAY_WEEKS_FROM."""
    d = db.drop_date(week_of) if week_of >= TUESDAY_WEEKS_FROM else date.fromisoformat(week_of)
    return datetime(d.year, d.month, d.day, tzinfo=PACIFIC)


def lock_at(week_of):
    """End of Monday, Pacific (weeks start on Tuesday; the next week's
    artists go up Tuesday afternoon). Weeks before TUESDAY_WEEKS_FROM
    locked at the end of Sunday."""
    return week_start(week_of) + timedelta(days=7)


def is_locked(week_of, now=None):
    return (now or datetime.now(timezone.utc)) >= lock_at(week_of)


def _parse(ts):
    t = datetime.fromisoformat(ts)
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def _metric_pct(points, lock):
    """% change of one metric from the lock to its latest value.
    points: [(datetime, value)] oldest first, values not None."""
    before = [p for p in points if p[0] <= lock]
    after = [p for p in points if p[0] > lock]
    start = before[-1] if before else (after[0] if after else None)
    end = points[-1] if points else None
    if not start or not end or end[0] <= start[0] or not start[1]:
        return None
    return (end[1] - start[1]) / start[1] * 100


SNAPSHOT_EVERY_HOURS = 4  # the scheduled refresh (.github/workflows/refresh.yml)


def start_for(user_id, week_of, confirms):
    """When a user's picks for a week start growing: the moment they
    confirmed them, or the weekly lock if they never did.
    confirms: {(user_id, week_of): confirmed_at iso}."""
    lock = lock_at(week_of)
    c = confirms.get((user_id, week_of))
    return min(_parse(c), lock) if c else lock


def pick_start(row, confirms):
    """When ONE pick starts growing: its own started_at (picks added after the
    user confirmed), else the week's confirm / lock time."""
    s = row.get("started_at")
    if s:
        return min(_parse(s), lock_at(row["week_of"]))
    return start_for(row["user_id"], row["week_of"], confirms)


# Spotify monthly listeners and top-song streams count toward picks that
# start on or after this week's drop; earlier picks keep the YouTube +
# Instagram formula they were played with.
SPOTIFY_FROM = datetime(2026, 12, 15, tzinfo=PACIFIC)


def _streams_pct(rows, lock):
    """% change in all-time streams of the artist's top songs, counting only
    songs listed at both ends (a song entering or leaving their top 10
    would otherwise look like a jump)."""
    pts = [(t, tr) for t, tr in rows if tr]
    before = [p for p in pts if p[0] <= lock]
    after = [p for p in pts if p[0] > lock]
    start = before[-1] if before else (after[0] if after else None)
    end = pts[-1] if pts else None
    if not start or not end or end[0] <= start[0]:
        return None
    both = [k for k in start[1] if k in end[1]]
    s0 = sum(start[1][k] for k in both)
    if not both or not s0:
        return None
    return (sum(end[1][k] for k in both) - s0) / s0 * 100


def growth(points, start, close):
    """Blended growth for one pick, from `start` (confirm or lock) to `close`
    (the latest daily close). points: [(captured_at, youtube_views,
    instagram_followers, spotify_listeners, spotify_tracks)] oldest first.
    Returns (multiplier, status, detail).
    status: "open" (hasn't started), "tracking" (no change to compare yet)
    or "live". detail holds each raw % and growth_pct (before the boost)."""
    detail = {"youtube_pct": None, "instagram_pct": None, "listeners_pct": None,
              "streams_pct": None, "growth_pct": None}
    if close < start:
        return 1.0, "open", detail
    lock = start
    rows = [(_parse(p[0]),) + tuple(p[1:]) + (None,) * (5 - len(p)) for p in points]
    rows = [r for r in rows if r[0] <= close]
    yt = _metric_pct([(r[0], r[1]) for r in rows if r[1]], lock)
    ig = _metric_pct([(r[0], r[2]) for r in rows if r[2]], lock)
    sl = ss = None
    if start >= SPOTIFY_FROM:
        sl = _metric_pct([(r[0], r[3]) for r in rows if r[3]], lock)
        ss = _streams_pct([(r[0], r[4]) for r in rows], lock)
    found = [p for p in (yt, ig, sl, ss) if p is not None]
    detail.update(youtube_pct=yt, instagram_pct=ig, listeners_pct=sl, streams_pct=ss)
    if not found:
        return 1.0, "tracking", detail
    g = sum(found) / len(found)
    detail["growth_pct"] = g
    return max(0.0, 1 + BOOST * g / 100), "live", detail


# ---------------------------------------------------------------- the market --
def ticker(slug, name):
    """The artist's market symbol: seed.TICKERS, else the first letters of
    their name ("Kid Apollo" -> "KIDA")."""
    from . import seed

    t = getattr(seed, "TICKERS", {}).get(slug)
    if t:
        return t
    letters = "".join(c for c in (name or slug) if c.isalnum()).upper()
    return letters[:4] or "?"


def _price_at(points, start, t):
    """An artist's share price at time t: $1.00Q at the start of the week,
    moving with the same boosted growth as the picks (floored at 0)."""
    return growth(points, start, t)[0]


HOT_MIN_PCT = 5.0  # a week's top gainer gets the fire badge at +5% or more


def market(week_of=None, now=None):
    """The market board: each of the week's artists as a stock that opened at
    $1.00Q on Tuesday (week start) and moves with their real growth, with a
    price at every snapshot since, today's change (vs ~24 hours ago) and the
    week's change. Plus the QD Index: the average of the five. Saved
    snapshots only, no API calls."""
    week_of = week_of or db.latest_week()
    now = now or datetime.now(timezone.utc)
    artists = db.week_artists(week_of)
    series = db.view_snapshots([a["id"] for a in artists])
    open_at = week_start(week_of)
    day_ago = now - timedelta(hours=24)
    stakes = [i for i in db.all_investments() if i["week_of"] == week_of]
    times = sorted({_parse(t) for pts in series.values() for t, *_ in pts if open_at < _parse(t) <= now})
    marks = [open_at] + times
    out = []
    for a in artists:
        pts = series[a["id"]]
        price = _price_at(pts, open_at, now)
        prev = _price_at(pts, open_at, day_ago) if day_ago > open_at else 1.0
        status = growth(pts, open_at, now)[1]
        out.append({
            "slug": a["slug"], "name": a["name"], "ticker": ticker(a["slug"], a["name"]),
            "invest_href": a["invest_href"] or "", "profile_href": a["profile_href"] or "",
            "price": round(price, 4),
            "day_pct": round((price - prev) / prev * 100, 2) if prev else None,
            "week_pct": round((price - 1) * 100, 2),
            "status": status,
            "series": [[t.isoformat(), round(_price_at(pts, open_at, t), 4)] for t in marks],
            "backers": len({i["user_id"] for i in stakes if i["artist_id"] == a["id"]}),
        })
    n = len(out) or 1
    index = {
        "ticker": "QDX", "name": "QD Index",
        "price": round(sum(x["price"] for x in out) / n, 4),
        "series": [[t, round(sum(x["series"][k][1] for x in out) / n, 4)]
                   for k, (t, _) in enumerate(out[0]["series"])] if out else [],
    }
    prev_idx = sum(_price_at(series[a["id"]], open_at, day_ago) if day_ago > open_at else 1.0 for a in artists) / n
    index["day_pct"] = round((index["price"] - prev_idx) / prev_idx * 100, 2) if prev_idx else None
    index["week_pct"] = round((index["price"] - 1) * 100, 2)
    # The "hot pick": this week's biggest gainer, if it's up HOT_MIN_PCT or
    # more (shown with a fire badge on the market and the homepage).
    best = max(out, key=lambda x: x["week_pct"], default=None)
    hot = best["slug"] if best and best["week_pct"] >= HOT_MIN_PCT else None
    for x in out:
        x["hot"] = x["slug"] == hot
    return {
        "hot": hot,
        "week_of": week_of, "open_at": open_at.isoformat(), "lock_at": lock_at(week_of).isoformat(),
        "locked": is_locked(week_of, now), "boost": BOOST,
        "backers": len({i["user_id"] for i in stakes}),
        "updated_at": times[-1].isoformat() if times else None,
        "snapshot_every_hours": SNAPSHOT_EVERY_HOURS,
        "artists": out, "index": index,
    }


def all_time(now=None):
    """The all-time market: every artist ever featured, each as a stock that
    opened at $1.00Q on their own drop day and has moved with their real
    growth since (same boosted formula as the weekly market and the picks).
    Ranked by price, highest first. series = one price per Pacific day (the
    last snapshot that day) plus now. Saved snapshots only, no API calls."""
    now = now or datetime.now(timezone.utc)
    weeks = db.get_weeks()
    current = weeks[0] if weeks else None
    artists = [(w, a) for w in weeks for a in db.week_artists(w)]
    series = db.view_snapshots([a["id"] for _, a in artists])
    out = []
    for w, a in artists:
        pts = series[a["id"]]
        open_at = week_start(w)
        if open_at > now:
            continue  # a week that hasn't dropped yet
        days = {}
        for t, *_ in pts:
            pt = _parse(t)
            if open_at < pt <= now:
                days[pt.astimezone(PACIFIC).date()] = pt  # last snapshot each day
        marks = [open_at] + sorted(days.values())
        if marks[-1] < now:
            marks.append(now)
        price = _price_at(pts, open_at, now)
        week_ago = now - timedelta(days=7)
        prev = _price_at(pts, open_at, week_ago) if week_ago > open_at else 1.0
        out.append({
            "slug": a["slug"], "name": a["name"], "ticker": ticker(a["slug"], a["name"]),
            "profile_href": a["profile_href"] or "", "invest_href": a["invest_href"] or "",
            "week_of": w, "drop": db.drop_date(w).isoformat(), "current": w == current,
            "status": growth(pts, open_at, now)[1],
            "price": round(price, 4),
            "pct": round((price - 1) * 100, 2),
            "week_pct": round((price - prev) / prev * 100, 2) if prev else None,
            "series": [[t.isoformat(), round(_price_at(pts, open_at, t), 4)] for t in marks],
        })
    out.sort(key=lambda x: x["price"], reverse=True)
    return {"boost": BOOST, "artists": out, "updated_at": now.isoformat()}


# ------------------------------------------------------------ the game state --
def _money(x):
    return round(x + 1e-9, 2)


def _r(p):
    return None if p is None else round(p, 2)


def validate_stakes(stakes, artists):
    """stakes {slug: dollars} -> {artist_id: dollars}, or raise ValueError
    with a message for the visitor."""
    by_slug = {a["slug"]: a for a in artists}
    out = {}
    for slug, amount in (stakes or {}).items():
        if slug not in by_slug:
            raise ValueError("That artist isn't in this week's lineup.")
        if not isinstance(amount, int) or isinstance(amount, bool):
            raise ValueError("Investments are whole dollars.")
        if amount < 0 or amount > MAX_PER_ARTIST:
            raise ValueError(f"You can put $0Q to ${MAX_PER_ARTIST}Q into each artist.")
        out[by_slug[slug]["id"]] = amount
    if sum(out.values()) > WEEKLY_BUDGET:
        raise ValueError(f"That's more than your ${WEEKLY_BUDGET}Q for the week.")
    return out


def check_unlocks(stakes, artists, current, unlocked):
    """The Instagram gate. Putting more Q dollars into an artist needs a click
    through to that artist's Instagram first (`unlocked` = slugs this user has
    clicked). The index fund (every artist at INDEX_FUND_EACH) only needs the
    week's featured artist. `current` is {artist_id: dollars} already placed,
    so picks made before the gate existed can stay as they are. Raises
    ValueError with a message for the visitor."""
    by_slug = {a["slug"]: a for a in artists}
    featured = next((a for a in artists if a.get("is_featured")), None)
    is_index = (len(stakes) == len(artists) and
                all(v == INDEX_FUND_EACH for v in stakes.values()))
    if is_index and featured and featured["slug"] in unlocked:
        return
    for slug, amount in (stakes or {}).items():
        a = by_slug[slug]
        if amount > current.get(a["id"], 0) and slug not in unlocked:
            if is_index and featured:
                raise ValueError(f"To unlock the index fund, follow {featured['name']} on Instagram first (button on their Invest page).")
            raise ValueError(f"Follow {a['name']} on Instagram first to put Q dollars in (button on their Invest page).")


def week_state(user=None, week_of=None, now=None):
    """Everything the Invest page and portfolio need for one week: each
    artist's crowd total, the user's stakes and their current play value."""
    week_of = week_of or db.latest_week()
    now = now or datetime.now(timezone.utc)
    artists = db.week_artists(week_of)
    ids = [a["id"] for a in artists]
    series = db.view_snapshots(ids)
    stakes = [i for i in db.all_investments() if i["week_of"] == week_of]
    confirms = db.all_confirmations(user["id"]) if user else {}
    start = start_for(user["id"], week_of, confirms) if user else lock_at(week_of)
    close = now  # the market never closes: values move with every snapshot

    mine ={i["artist_id"]: i["amount"] for i in stakes if user and i["user_id"] == user["id"]}
    mine_start = {i["artist_id"]: pick_start(i, confirms) for i in stakes if user and i["user_id"] == user["id"]}
    out = []
    for a in artists:
        st = mine_start.get(a["id"], start)
        mult, status, detail = growth(series[a["id"]], st, close)
        day_ago = close - timedelta(hours=24)
        mult_day = growth(series[a["id"]], st, day_ago)[0] if day_ago > st else 1.0
        crowd = [i["amount"] for i in stakes if i["artist_id"] == a["id"]]
        stake = mine.get(a["id"], 0)
        out.append({
            "slug": a["slug"],
            "name": a["name"],
            "ticker": ticker(a["slug"], a["name"]),
            "day_change": _money(stake * (mult - mult_day)),
            "invest_href": a["invest_href"] or "",
            "profile_href": a["profile_href"] or "",
            "instagram_url": a.get("instagram_url") or "",
            "featured": bool(a.get("is_featured")),
            "crowd_total": sum(crowd),
            "crowd_fans": len(crowd),
            "growth_pct": _r(detail["growth_pct"]),
            "youtube_pct": _r(detail["youtube_pct"]),
            "instagram_pct": _r(detail["instagram_pct"]),
            "listeners_pct": _r(detail["listeners_pct"]),
            "streams_pct": _r(detail["streams_pct"]),
            "change_pct": round((mult - 1) * 100, 1) if status == "live" else None,
            "status": status,
            "stake": stake,
            "value": _money(stake * mult),
        })
    spent = sum(a["stake"] for a in out)
    return {
        "week_of": week_of,
        "budget": WEEKLY_BUDGET,
        "boost": BOOST,
        "max_per_artist": MAX_PER_ARTIST,
        "index_fund_each": INDEX_FUND_EACH,
        "locked": is_locked(week_of, now),
        "lock_at": lock_at(week_of).isoformat(),
        # The user locked their own picks early with "Confirm my picks".
        "confirmed": bool(user and confirms.get((user["id"], week_of))),
        # When this user's picks start growing (confirm or lock); the first
        # change shows with the next snapshot (every SNAPSHOT_EVERY_HOURS).
        "starts_at": start.isoformat(),
        "snapshot_every_hours": SNAPSHOT_EVERY_HOURS,
        "spent": spent,
        "left": WEEKLY_BUDGET - spent,
        "value": _money(sum(a["value"] for a in out)),
        "day_change": _money(sum(a["day_change"] for a in out)),
        "artists": out,
        # Artists whose Instagram this user has clicked through to (this
        # unlocks their stake box; the featured one unlocks the index fund).
        "ig_unlocked": sorted(db.ig_unlocked_slugs(user["id"])) if user else [],
        "user": public_user(user),
    }


def public_user(user):
    if not user:
        return None
    return {"display_name": user["display_name"], "email": user["email"],
            "on_leaderboard": bool(user["on_leaderboard"])}


def _valued(rows, now=None):
    """Attach value to each stake row: the artist's growth from when that
    user's picks started (confirm or lock) to the latest daily close."""
    ids = sorted({r["artist_id"] for r in rows})
    series = db.view_snapshots(ids)
    confirms = db.all_confirmations()
    close = now or datetime.now(timezone.utc)
    cache = {}
    for r in rows:
        start = pick_start(r, confirms)
        key = (r["artist_id"], start)
        if key not in cache:
            day_ago = close - timedelta(hours=24)
            cache[key] = (growth(series[r["artist_id"]], start, close)[0],
                          growth(series[r["artist_id"]], start, day_ago)[0] if day_ago > start else 1.0)
        r["value"] = r["amount"] * cache[key][0]
        r["value_day_ago"] = r["amount"] * cache[key][1]
    return rows


def portfolio(user, now=None):
    """The user's every week, newest first, plus all-time totals."""
    rows = _valued(db.all_investments(user["id"]), now)
    names, slugs = {}, {}
    for w in {r["week_of"] for r in rows}:
        for a in db.week_artists(w):
            names[a["id"]] = a["name"]
            slugs[a["id"]] = a["slug"]
    weeks = defaultdict(list)
    for r in rows:
        weeks[r["week_of"]].append(r)
    out = []
    for w in sorted(weeks, reverse=True):
        rs = weeks[w]
        out.append({
            "week_of": w,
            "put_in": sum(r["amount"] for r in rs),
            "value": _money(sum(r["value"] for r in rs)),
            "day_change": _money(sum(r["value"] - r["value_day_ago"] for r in rs)),
            "stakes": [{"name": names.get(r["artist_id"], "?"),
                        "ticker": ticker(slugs.get(r["artist_id"], ""), names.get(r["artist_id"], "")),
                        "amount": r["amount"], "value": _money(r["value"]),
                        "day_change": _money(r["value"] - r["value_day_ago"])} for r in rs],
        })
    put_in = sum(w["put_in"] for w in out)
    value = _money(sum(w["value"] for w in out))
    return {"weeks": out, "put_in": put_in, "value": value,
            "gain": _money(value - put_in),
            "day_change": _money(sum(w["day_change"] for w in out)),
            "user": public_user(user)}


def portfolio_history(user, now=None, artist_id=None):
    """The user's total Q$ value over time (the portfolio growth chart), like
    a crypto chart: the market never closes, so there's a point at every
    stats snapshot since their picks started. put_in steps up as each week's
    picks start; value = what those picks were worth at that moment.
    With artist_id: just that one pick ("your pick since you invested")."""
    now = now or datetime.now(timezone.utc)
    rows = db.all_investments(user["id"])
    if artist_id is not None:
        rows = [r for r in rows if r["artist_id"] == artist_id]
    if not rows:
        return {"points": [], "first_start": None, "snapshot_every_hours": SNAPSHOT_EVERY_HOURS}
    confirms = db.all_confirmations(user["id"])
    starts = [pick_start(r, confirms) for r in rows]
    first = min(starts)
    meta = {"first_start": first.isoformat(), "snapshot_every_hours": SNAPSHOT_EVERY_HOURS}
    if now < first:
        return {"points": [], **meta}
    series = db.view_snapshots(sorted({r["artist_id"] for r in rows}))

    def point(t):
        put_in, value = 0, 0.0
        for r, start in zip(rows, starts):
            if start > t:
                continue
            put_in += r["amount"]
            value += r["amount"] * growth(series[r["artist_id"]], start, t)[0]
        return {"at": t.isoformat(), "put_in": put_in, "value": _money(value)}

    # When you started (your Q$ as put in), then a point at every snapshot
    # of your artists after that.
    times = sorted({_parse(t) for a in series.values() for t, *_ in a})
    points = [point(first)] + [point(t) for t in times if first < t <= now]
    return {"points": points, **meta}


def leaderboard(limit=10, now=None):
    """Top all-time play-money gains, by display name. People who opted out
    are left off. Only names and totals are shown, never individual picks."""
    rows = _valued(db.all_investments(), now)
    people = {}
    for r in rows:
        if not r["on_leaderboard"]:
            continue
        p = people.setdefault(r["user_id"], {"name": r["display_name"], "put_in": 0,
                                             "value": 0.0, "weeks": set()})
        p["put_in"] += r["amount"]
        p["value"] += r["value"]
        p["weeks"].add(r["week_of"])
    ranked = sorted(people.values(), key=lambda p: (p["value"] - p["put_in"]), reverse=True)
    return [{"name": p["name"], "weeks": len(p["weeks"]), "put_in": p["put_in"],
             "value": _money(p["value"]), "gain": _money(p["value"] - p["put_in"])}
            for p in ranked[:limit]]


# ------------------------------------------------- owner moderation tools --
# Rename or hide a display name that got past the filter (backend/names.py).
# Locally this edits data.db; for the live site add USE_LIVE_DB=1:
#   USE_LIVE_DB=1 python -m backend.play --rename "Old Name" "New Name"
#   USE_LIVE_DB=1 python -m backend.play --hide "Name"
if __name__ == "__main__":
    import sys

    try:
        from dotenv import load_dotenv

        load_dotenv()
    except ImportError:
        pass

    args = sys.argv[1:]
    if len(args) == 3 and args[0] == "--rename":
        user = db.get_user_by_name_key(name_key(args[1]))
        new = clean_name(args[2])
        if not user:
            sys.exit(f"No account named {args[1]!r}.")
        if not new:
            sys.exit("New name: 2 to 24 letters, numbers, spaces, dots, dashes or underscores.")
        if db.get_user_by_name_key(name_key(new)):
            sys.exit(f"{new!r} is already taken.")
        db.rename_user(user["id"], new, name_key(new))
        print(f"Renamed {user['display_name']!r} to {new!r}.")
    elif len(args) == 2 and args[0] == "--hide":
        user = db.get_user_by_name_key(name_key(args[1]))
        if not user:
            sys.exit(f"No account named {args[1]!r}.")
        db.set_on_leaderboard(user["id"], False)
        print(f"{user['display_name']!r} is off the leaderboard.")
    else:
        sys.exit('Usage: python -m backend.play --rename "Old" "New" | --hide "Name"')
