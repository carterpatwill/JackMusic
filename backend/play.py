"""Play-money investing: accounts and the weekly $10 game.

Play money only. It has no cash value: no payments, no withdrawals, no
prizes. Rules:

- Every account gets WEEKLY_BUDGET ($10) per week, for that week's artists.
- $1 to MAX_PER_ARTIST ($5) per artist, whole dollars. Unspent money does
  not carry over. "Index fund" = $2 in each of the five.
- Splits can be changed until the lock (end of Sunday, Pacific, of the
  week; the next week's artists go up Monday afternoon). After that each
  stake moves with the artist's real growth, from the saved snapshots (no
  API calls), with no end date:
      youtube_pct   = % change in YouTube channel views since the lock
      instagram_pct = % change in Instagram followers since the lock
      growth        = average of the two (50/50; whichever exist)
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
BOOST = 10  # growth multiplier: +2% real growth = +20% Q dollars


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
def week_start(week_of):
    d = date.fromisoformat(week_of)
    return datetime(d.year, d.month, d.day, tzinfo=PACIFIC)


def lock_at(week_of):
    """End of Sunday, Pacific (weeks start on Monday; the next week's
    artists go up Monday afternoon)."""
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


def daily_close(now=None):
    """The most recent midnight, Pacific. Q$ values only move once a day, at
    this "market close": a pick confirmed today shows its first change
    tomorrow."""
    now = (now or datetime.now(timezone.utc)).astimezone(PACIFIC)
    return now.replace(hour=0, minute=0, second=0, microsecond=0)


def start_for(user_id, week_of, confirms):
    """When a user's picks for a week start growing: the moment they
    confirmed them, or the Sunday lock if they never did.
    confirms: {(user_id, week_of): confirmed_at iso}."""
    lock = lock_at(week_of)
    c = confirms.get((user_id, week_of))
    return min(_parse(c), lock) if c else lock


def growth(points, start, close):
    """Blended growth for one pick, from `start` (confirm or lock) to `close`
    (the latest daily close). points: [(captured_at, youtube_views,
    instagram_followers)] oldest first. Returns (multiplier, status, detail).
    status: "open" (hasn't started), "tracking" (no change to compare yet)
    or "live". detail holds the raw youtube_pct / instagram_pct /
    growth_pct (before the boost)."""
    detail = {"youtube_pct": None, "instagram_pct": None, "growth_pct": None}
    if close < start:
        return 1.0, "open", detail
    lock = start
    rows = [(_parse(t), yt, ig) for t, yt, ig in points]
    rows = [r for r in rows if r[0] <= close]
    yt = _metric_pct([(t, v) for t, v, _ in rows if v], lock)
    ig = _metric_pct([(t, v) for t, _, v in rows if v], lock)
    found = [p for p in (yt, ig) if p is not None]
    detail.update(youtube_pct=yt, instagram_pct=ig)
    if not found:
        return 1.0, "tracking", detail
    g = sum(found) / len(found)
    detail["growth_pct"] = g
    return max(0.0, 1 + BOOST * g / 100), "live", detail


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
            raise ValueError(f"You can put Q$0 to Q${MAX_PER_ARTIST} into each artist.")
        out[by_slug[slug]["id"]] = amount
    if sum(out.values()) > WEEKLY_BUDGET:
        raise ValueError(f"That's more than your Q${WEEKLY_BUDGET} for the week.")
    return out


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
    close = daily_close(now)

    mine = {i["artist_id"]: i["amount"] for i in stakes if user and i["user_id"] == user["id"]}
    out = []
    for a in artists:
        mult, status, detail = growth(series[a["id"]], start, close)
        crowd = [i["amount"] for i in stakes if i["artist_id"] == a["id"]]
        stake = mine.get(a["id"], 0)
        out.append({
            "slug": a["slug"],
            "name": a["name"],
            "invest_href": a["invest_href"] or "",
            "profile_href": a["profile_href"] or "",
            "crowd_total": sum(crowd),
            "crowd_fans": len(crowd),
            "growth_pct": _r(detail["growth_pct"]),
            "youtube_pct": _r(detail["youtube_pct"]),
            "instagram_pct": _r(detail["instagram_pct"]),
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
        # When this user's picks start growing (confirm or lock), and the
        # first daily close after that, when the first change shows.
        "starts_at": start.isoformat(),
        "first_change_at": (daily_close(start) + timedelta(days=1)).isoformat(),
        "spent": spent,
        "left": WEEKLY_BUDGET - spent,
        "value": _money(sum(a["value"] for a in out)),
        "artists": out,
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
    close = daily_close(now)
    cache = {}
    for r in rows:
        start = start_for(r["user_id"], r["week_of"], confirms)
        key = (r["artist_id"], start)
        if key not in cache:
            cache[key] = growth(series[r["artist_id"]], start, close)[:2]
        r["value"] = r["amount"] * cache[key][0]
    return rows


def portfolio(user, now=None):
    """The user's every week, newest first, plus all-time totals."""
    rows = _valued(db.all_investments(user["id"]), now)
    names = {}
    for w in {r["week_of"] for r in rows}:
        for a in db.week_artists(w):
            names[a["id"]] = a["name"]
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
            "stakes": [{"name": names.get(r["artist_id"], "?"), "amount": r["amount"],
                        "value": _money(r["value"])} for r in rs],
        })
    put_in = sum(w["put_in"] for w in out)
    value = _money(sum(w["value"] for w in out))
    return {"weeks": out, "put_in": put_in, "value": value,
            "gain": _money(value - put_in), "user": public_user(user)}


def portfolio_history(user, now=None, artist_id=None):
    """The user's total Q$ value over time, one point a day from their first
    lock to now (for the portfolio growth chart). put_in steps up as each
    week's picks lock; value = what those picks are worth at that time.
    With artist_id: just that one pick ("your pick since you invested")."""
    now = now or datetime.now(timezone.utc)
    rows = db.all_investments(user["id"])
    if artist_id is not None:
        rows = [r for r in rows if r["artist_id"] == artist_id]
    if not rows:
        return {"points": [], "first_start": None, "first_change_at": None}
    confirms = db.all_confirmations(user["id"])
    starts = {r["week_of"]: start_for(user["id"], r["week_of"], confirms) for r in rows}
    first = min(starts.values())
    first_change = daily_close(first) + timedelta(days=1)
    meta = {"first_start": first.isoformat(), "first_change_at": first_change.isoformat()}
    if now < first:
        return {"points": [], **meta}
    series = db.view_snapshots(sorted({r["artist_id"] for r in rows}))

    def point(t):
        put_in, value = 0, 0.0
        for r in rows:
            start = starts[r["week_of"]]
            if start > t:
                continue
            put_in += r["amount"]
            value += r["amount"] * growth(series[r["artist_id"]], start, t)[0]
        return {"at": t.isoformat(), "put_in": put_in, "value": _money(value)}

    # The day you started (your Q$ as put in), then one point per daily close.
    points = [point(first)]
    t, last = first_change, daily_close(now)
    while t <= last:
        points.append(point(t))
        t = daily_close(t + timedelta(days=1, hours=2))  # next midnight (DST-safe)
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
