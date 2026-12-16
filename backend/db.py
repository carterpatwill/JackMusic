"""Database layer: schema, seeding, and the queries that compute the real
week-over-week trend from stored snapshots.

Two backends, same code:
- On the host (Render sets RENDER), DATABASE_URL (a free Neon Postgres) is
  used so the stats history survives redeploys (Render's free disk is wiped
  on each one).
- Locally, a SQLite file (data.db at the project root), even if .env has
  DATABASE_URL: local work and drafts must never write to the live database
  (or spend its free compute). Opt in with USE_LIVE_DB=1. To get the live
  site's saved data locally without any API calls:
      python -m backend.db --pull-live

Queries are written once in SQLite style (`?` and `:name` placeholders);
_PgConn translates them for Postgres. No ORM.
"""

import os
import re
import sqlite3
from datetime import datetime, timedelta, timezone

from . import seed

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data.db")


def _live_database_url():
    return os.environ.get("DATABASE_URL", "").strip()


def _database_url():
    if os.environ.get("RENDER") or os.environ.get("USE_LIVE_DB", "").strip() == "1":
        return _live_database_url()
    return ""


def using_postgres():
    return _database_url().startswith(("postgres://", "postgresql://"))


_NAMED = re.compile(r"(?<!:):([A-Za-z_]\w*)")


def _to_pg(sql):
    sql = sql.replace("%", "%%").replace("?", "%s")
    return _NAMED.sub(r"%(\1)s", sql)


class _PgConn:
    """Tiny sqlite3-style wrapper over psycopg: execute() / executescript() /
    commit() / close(), rows readable as row["column"]."""

    def __init__(self, url):
        import psycopg
        from psycopg.rows import dict_row

        self._conn = psycopg.connect(url, row_factory=dict_row, connect_timeout=15)

    def execute(self, sql, params=()):
        return self._conn.execute(_to_pg(sql), params)

    def executescript(self, script):
        script = script.replace("INTEGER PRIMARY KEY AUTOINCREMENT", "SERIAL PRIMARY KEY")
        for stmt in script.split(";"):
            if stmt.strip():
                self._conn.execute(stmt)
        self._conn.commit()

    def commit(self):
        self._conn.commit()

    def close(self):
        self._conn.close()


def connect():
    if using_postgres():
        return _PgConn(_database_url())
    return _sqlite()


def _sqlite():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


# ig_clicks (at the end of SCHEMA) logs every click on an artist's Instagram
# link from the site: user_id when logged in, visitor_id a random id kept in
# the browser. Keep SQL comments and semicolons out of SCHEMA: the Postgres
# wrapper splits the script on semicolons.
SCHEMA = """
CREATE TABLE IF NOT EXISTS artists (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    slug          TEXT UNIQUE NOT NULL,
    name          TEXT NOT NULL,
    week_of       TEXT NOT NULL,
    tag           TEXT,
    tag_color     TEXT,
    tag_bg        TEXT,
    bio           TEXT,
    spotify_id    TEXT,
    youtube_url   TEXT,
    youtube_channel_id TEXT,   -- resolved once by refresh.py, then cached
    instagram_url TEXT,
    card_photo    TEXT,
    title_font    TEXT,
    profile_href  TEXT,
    invest_href   TEXT,
    is_featured   INTEGER DEFAULT 0,
    sort_order    INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS snapshots (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    artist_id          INTEGER NOT NULL REFERENCES artists(id) ON DELETE CASCADE,
    captured_at        TEXT NOT NULL,
    spotify_followers  INTEGER,
    spotify_popularity INTEGER,
    youtube_subs       INTEGER,
    youtube_views      INTEGER,
    instagram_followers INTEGER,
    instagram_views    INTEGER
);

CREATE INDEX IF NOT EXISTS idx_snapshots_artist ON snapshots(artist_id, captured_at);

CREATE TABLE IF NOT EXISTS api_cache (
    key        TEXT PRIMARY KEY,
    payload    TEXT NOT NULL,
    fetched_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS subscribers (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    email        TEXT UNIQUE NOT NULL,
    subscribed_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS users (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    email          TEXT UNIQUE NOT NULL,
    display_name   TEXT NOT NULL,
    name_key       TEXT UNIQUE NOT NULL,
    password_hash  TEXT NOT NULL,
    on_leaderboard INTEGER NOT NULL DEFAULT 1,
    created_at     TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS confirmations (
    user_id      INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    week_of      TEXT NOT NULL,
    confirmed_at TEXT NOT NULL,
    PRIMARY KEY (user_id, week_of)
);

CREATE TABLE IF NOT EXISTS investments (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    artist_id  INTEGER NOT NULL REFERENCES artists(id) ON DELETE CASCADE,
    week_of    TEXT NOT NULL,
    amount     INTEGER NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE (user_id, artist_id)
);

CREATE TABLE IF NOT EXISTS ig_clicks (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    artist_id  INTEGER NOT NULL REFERENCES artists(id) ON DELETE CASCADE,
    user_id    INTEGER REFERENCES users(id) ON DELETE SET NULL,
    visitor_id TEXT,
    source     TEXT,
    clicked_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_ig_clicks_artist ON ig_clicks(artist_id, clicked_at);

CREATE TABLE IF NOT EXISTS watchlist (
    slug               TEXT PRIMARY KEY,
    name               TEXT NOT NULL,
    instagram_url      TEXT,
    youtube_url        TEXT,
    youtube_channel_id TEXT,
    added_at           TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS watch_snapshots (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    slug                TEXT NOT NULL,
    captured_at         TEXT NOT NULL,
    youtube_subs        INTEGER,
    youtube_views       INTEGER,
    instagram_followers INTEGER
);
CREATE INDEX IF NOT EXISTS idx_watch_snapshots ON watch_snapshots(slug, captured_at);
"""


_ARTIST_FIELDS = (
    "slug", "name", "week_of", "tag", "tag_color", "tag_bg", "bio", "spotify_id",
    "youtube_url", "instagram_url", "card_photo", "title_font",
    "profile_href", "invest_href", "is_featured", "sort_order", "lastfm_name",
)


def init_db():
    """Create tables, then sync seed.py's artists into the DB.

    Artists are matched by slug: new ones are inserted, existing ones get
    their details (week, order, bio, links...) updated from seed.py. Earlier
    weeks' artists, snapshots and subscribers are never touched. So with a
    persistent database, editing seed.py and redeploying is all it takes."""
    conn = connect()
    conn.executescript(SCHEMA)
    _migrate(conn)
    sync_seed(conn)
    conn.close()


def ensure_schema():
    """Create any missing tables, WITHOUT syncing seed.py. For tools that run
    against the live DB from a laptop (backend/watch.py): init_db() would
    publish whatever draft week is in the local seed.py."""
    conn = connect()
    conn.executescript(SCHEMA)
    _migrate(conn)
    conn.close()


def _columns(conn, table):
    if isinstance(conn, _PgConn):
        rows = conn.execute(
            "SELECT column_name AS name FROM information_schema.columns WHERE table_name = ?",
            (table,),
        ).fetchall()
    else:
        rows = conn.execute(f"PRAGMA table_info({table})").fetchall()
    return {r["name"] for r in rows}


def _migrate(conn):
    """Add columns introduced after a database was first created."""
    if "instagram_followers" not in _columns(conn, "snapshots"):
        conn.execute("ALTER TABLE snapshots ADD COLUMN instagram_followers INTEGER")
    if "instagram_views" not in _columns(conn, "snapshots"):
        conn.execute("ALTER TABLE snapshots ADD COLUMN instagram_views INTEGER")
    snap_cols = _columns(conn, "snapshots")
    for col in ("lastfm_listeners", "lastfm_playcount", "spotify_listeners", "spotify_streams"):
        if col not in snap_cols:
            conn.execute(f"ALTER TABLE snapshots ADD COLUMN {col} INTEGER")
    if "spotify_tracks" not in snap_cols:
        # {track_id: all-time streams} for the artist's top songs (JSON), so
        # stream growth compares the same songs (backend/spotify_stats.py).
        conn.execute("ALTER TABLE snapshots ADD COLUMN spotify_tracks TEXT")
    if "lastfm_name" not in _columns(conn, "artists"):
        # Name to look up on Last.fm when it differs from the display name
        # (seed.py "lastfm_name"); NULL = use the artist's name.
        conn.execute("ALTER TABLE artists ADD COLUMN lastfm_name TEXT")
    if "started_at" not in _columns(conn, "investments"):
        # When this one pick started growing. NULL = the week's confirm / lock
        # time (every pick before this existed). Picks added AFTER the user
        # confirmed get their own time so they can't be backdated.
        conn.execute("ALTER TABLE investments ADD COLUMN started_at TEXT")
    for col in ("merch_url", "tickets_url"):
        # Hand-checked links from seed.py; NULL = the invest page says "Coming soon".
        if col not in _columns(conn, "artists"):
            conn.execute(f"ALTER TABLE artists ADD COLUMN {col} TEXT")
    conn.commit()


def sync_seed(conn):
    """Upsert seed.ARTISTS (this week's drop). Returns how many are new."""
    cols = ", ".join(_ARTIST_FIELDS)
    vals = ", ".join(f":{f}" for f in _ARTIST_FIELDS)
    updates = ", ".join(f"{f} = excluded.{f}" for f in _ARTIST_FIELDS if f != "slug")
    existing = {r["slug"] for r in conn.execute("SELECT slug FROM artists").fetchall()}
    for a in seed.ARTISTS:
        row = {f: a.get(f) for f in _ARTIST_FIELDS}
        row["week_of"] = seed.CURRENT_WEEK
        # A changed YouTube link must re-resolve its channel.
        conn.execute(
            "UPDATE artists SET youtube_channel_id = NULL "
            "WHERE slug = :slug AND COALESCE(youtube_url, '') <> COALESCE(:youtube_url, '')",
            row,
        )
        conn.execute(
            f"INSERT INTO artists ({cols}) VALUES ({vals}) "
            f"ON CONFLICT(slug) DO UPDATE SET {updates}",
            row,
        )
    # Hand-checked merch / ticket links for ANY week's artist (seed.LINKS).
    for slug, links in getattr(seed, "LINKS", {}).items():
        conn.execute(
            "UPDATE artists SET merch_url = :m, tickets_url = :t WHERE slug = :s",
            {"m": links.get("merch_url"), "t": links.get("tickets_url"), "s": slug},
        )
    conn.commit()
    return sum(1 for a in seed.ARTISTS if a["slug"] not in existing)


def _seed_artists(conn):
    sync_seed(conn)


def publish_week():
    """Add/refresh seed.py's current week WITHOUT touching earlier weeks, so
    the archive (/archive.html) keeps every past drop and its stats history.
    (The server also does this on every startup.)
    Returns (week_of, number of artists added)."""
    conn = connect()
    conn.executescript(SCHEMA)
    _migrate(conn)
    added = sync_seed(conn)
    conn.close()
    return seed.CURRENT_WEEK, added


def reseed():
    """Wipe ALL artists/snapshots (every week, including the archive) and
    re-insert only seed.py's current week. Subscribers kept. To add a new
    week and keep past ones, use publish_week() / --publish instead."""
    conn = connect()
    conn.executescript(SCHEMA)
    _migrate(conn)
    conn.execute("DELETE FROM snapshots")
    conn.execute("DELETE FROM artists")
    _seed_artists(conn)
    conn.commit()
    conn.close()


def get_weeks():
    conn = connect()
    rows = conn.execute(
        "SELECT DISTINCT week_of FROM artists ORDER BY week_of DESC"
    ).fetchall()
    conn.close()
    return [r["week_of"] for r in rows]


def latest_week():
    weeks = get_weeks()
    return weeks[0] if weeks else seed.CURRENT_WEEK


def drop_date(week_of):
    """The Tuesday a week went up. Drops moved to Tuesdays in Dec 2026; the
    stored week_of keys stay as they were (weeks up to 2026-12-07 are keyed
    by their Monday), so this is the Tuesday on or after the key. Show this
    date, never the raw key."""
    d = datetime.strptime(week_of, "%Y-%m-%d").date()
    return d + timedelta(days=(1 - d.weekday()) % 7)


# A trend compares the latest snapshot with one taken at least this long
# before it, so "+X%" is a real week-over-week change no matter how often
# Refresh is clicked. (Slightly under 7 days so a weekly refresh that runs a
# few hours early still counts.)
TREND_MIN_GAP = timedelta(days=6)


def _latest_and_week_ago(conn, artist_id):
    """Return (latest snapshot, most recent snapshot >= TREND_MIN_GAP older).
    Either may be None."""
    latest = conn.execute(
        "SELECT * FROM snapshots WHERE artist_id = ? ORDER BY captured_at DESC LIMIT 1",
        (artist_id,),
    ).fetchone()
    if not latest:
        return None, None
    cutoff = (datetime.fromisoformat(latest["captured_at"]) - TREND_MIN_GAP).isoformat()
    # The headline trend is YouTube views, so compare against an older
    # snapshot that has them (skips Instagram-only rows and failed fetches).
    need_yt = "AND youtube_views IS NOT NULL " if latest["youtube_views"] is not None else ""
    previous = conn.execute(
        "SELECT * FROM snapshots WHERE artist_id = ? AND captured_at <= ? "
        + need_yt + "ORDER BY captured_at DESC LIMIT 1",
        (artist_id, cutoff),
    ).fetchone()
    return latest, previous


def _spotify_numbers(conn, artist_id):
    """Latest Spotify monthly listeners / followers / top-song streams and
    their change vs. a snapshot ~a week older (its own comparison, since
    Spotify numbers start later than YouTube's)."""
    latest = conn.execute(
        "SELECT * FROM snapshots WHERE artist_id = ? AND spotify_listeners IS NOT NULL "
        "ORDER BY captured_at DESC LIMIT 1",
        (artist_id,),
    ).fetchone()
    out = {"spotify_listeners": None, "spotify_streams": None,
           "spotify_listeners_trend_pct": None, "spotify_streams_trend_pct": None}
    if not latest:
        return out
    out.update(spotify_listeners=latest["spotify_listeners"],
               spotify_streams=latest["spotify_streams"])
    if latest["spotify_followers"] is not None:
        out["spotify_followers"] = latest["spotify_followers"]
    cutoff = (datetime.fromisoformat(latest["captured_at"]) - TREND_MIN_GAP).isoformat()
    prev = conn.execute(
        "SELECT * FROM snapshots WHERE artist_id = ? AND spotify_listeners IS NOT NULL "
        "AND captured_at <= ? ORDER BY captured_at DESC LIMIT 1",
        (artist_id, cutoff),
    ).fetchone()
    if prev:
        out["spotify_listeners_trend_pct"] = _pct_change(latest["spotify_listeners"], prev["spotify_listeners"])
        out["spotify_streams_trend_pct"] = _pct_change(latest["spotify_streams"], prev["spotify_streams"])
    return out


def _first_snapshot_at(conn, artist_id):
    row = conn.execute(
        "SELECT MIN(captured_at) AS first FROM snapshots WHERE artist_id = ?",
        (artist_id,),
    ).fetchone()
    return row["first"] if row else None


def _pct_change(current, previous):
    if current is None or previous in (None, 0):
        return None
    return round((current - previous) / previous * 100, 1)


def get_artists_for_week(week_of=None):
    """Return artists for a week, each enriched with latest stats and the
    real week-over-week trend (latest snapshot vs. one ~a week older)."""
    week_of = week_of or latest_week()
    conn = connect()
    artist_rows = conn.execute(
        "SELECT * FROM artists WHERE week_of = ? ORDER BY sort_order ASC",
        (week_of,),
    ).fetchall()

    artists = []
    for ar in artist_rows:
        current, previous = _latest_and_week_ago(conn, ar["id"])

        stats = {
            "spotify_followers": current["spotify_followers"] if current else None,
            "spotify_popularity": current["spotify_popularity"] if current else None,
            "youtube_subs": current["youtube_subs"] if current else None,
            "youtube_views": current["youtube_views"] if current else None,
            "captured_at": current["captured_at"] if current else None,
            "followers_trend_pct": _pct_change(
                current["spotify_followers"] if current else None,
                previous["spotify_followers"] if previous else None,
            ),
            "popularity_delta": (
                (current["spotify_popularity"] - previous["spotify_popularity"])
                if current and previous
                and current["spotify_popularity"] is not None
                and previous["spotify_popularity"] is not None
                else None
            ),
            "subs_trend_pct": _pct_change(
                current["youtube_subs"] if current else None,
                previous["youtube_subs"] if previous else None,
            ),
            "views_trend_pct": _pct_change(
                current["youtube_views"] if current else None,
                previous["youtube_views"] if previous else None,
            ),
            "instagram_followers": current["instagram_followers"] if current else None,
            "ig_followers_trend_pct": _pct_change(
                current["instagram_followers"] if current else None,
                previous["instagram_followers"] if previous else None,
            ),
            **_spotify_numbers(conn, ar["id"]),
            "has_youtube_data": bool(current and current["youtube_views"] is not None),
            "has_data": current is not None,
            "has_trend": previous is not None,
            "trend_compared_to": previous["captured_at"] if previous else None,
            "tracking_since": _first_snapshot_at(conn, ar["id"]),
        }

        artists.append(
            {
                "slug": ar["slug"],
                "name": ar["name"],
                "tag": ar["tag"],
                "tag_color": ar["tag_color"],
                "tag_bg": ar["tag_bg"],
                "bio": ar["bio"],
                "spotify_url": (
                    f"https://open.spotify.com/artist/{ar['spotify_id']}"
                    if ar["spotify_id"]
                    else ""
                ),
                "youtube_url": ar["youtube_url"] or "",
                "has_youtube": bool(ar["youtube_url"]),
                "instagram_url": ar["instagram_url"] or "",
                "card_photo": (f"/assets/{ar['card_photo']}" if ar["card_photo"] else ""),
                "has_card_photo": bool(ar["card_photo"]),
                "title_font": ar["title_font"],
                "profile_href": ar["profile_href"] or "",
                "invest_href": ar["invest_href"] or "",
                "merch_url": ar["merch_url"] or "",
                "tickets_url": ar["tickets_url"] or "",
                "is_featured": bool(ar["is_featured"]),
                "stats": stats,
            }
        )
    conn.close()
    return artists


def get_spotify_id(slug):
    conn = connect()
    row = conn.execute(
        "SELECT spotify_id FROM artists WHERE slug = ?", (slug,)
    ).fetchone()
    conn.close()
    return row["spotify_id"] if row else None


def add_subscriber(email):
    conn = connect()
    cur = conn.execute(
        "INSERT INTO subscribers (email, subscribed_at) VALUES (?, ?) "
        "ON CONFLICT(email) DO NOTHING",
        (email.strip().lower(), datetime.now(timezone.utc).isoformat()),
    )
    created = cur.rowcount == 1  # 0 = already subscribed
    conn.commit()
    conn.close()
    return created


def get_artist(slug):
    conn = connect()
    row = conn.execute("SELECT * FROM artists WHERE slug = ?", (slug,)).fetchone()
    conn.close()
    return dict(row) if row else None


def set_channel_id(artist_id, channel_id):
    conn = connect()
    conn.execute(
        "UPDATE artists SET youtube_channel_id = ? WHERE id = ?", (channel_id, artist_id)
    )
    conn.commit()
    conn.close()


def get_week_trends(week_of=None):
    """YouTube views + subscribers and Instagram Reel views + followers over
    time for every artist in a week, oldest first, from the saved snapshots
    only (no API calls). Powers the homepage chart."""
    week_of = week_of or latest_week()
    conn = connect()
    artists = conn.execute(
        "SELECT id, slug, name, is_featured FROM artists WHERE week_of = ? "
        "ORDER BY sort_order ASC",
        (week_of,),
    ).fetchall()
    out = []
    for a in artists:
        rows = conn.execute(
            "SELECT captured_at, youtube_views, youtube_subs, instagram_views, "
            "instagram_followers, spotify_listeners, spotify_streams FROM snapshots "
            "WHERE artist_id = ? ORDER BY captured_at ASC",
            (a["id"],),
        ).fetchall()
        points = [dict(r) for r in rows]
        out.append(
            {
                "slug": a["slug"],
                "name": a["name"],
                "is_featured": bool(a["is_featured"]),
                "points": points,
            }
        )
    conn.close()
    return {"week_of": week_of, "artists": out}


# ------------------------------------------------------------ watch list --
# Upcoming artists, tracked before they're featured so they launch with real
# growth history (backend/watch.py). Kept in the DB, not seed.py, because
# the repo is public: names here never appear on the site or in the code.
# Nothing public reads these tables; the scheduled refresh fills
# watch_snapshots (about once a day each) and scout.py adds them to the
# artist's growth once they're published under the same slug.
def watch_list():
    conn = connect()
    rows = conn.execute("SELECT * FROM watchlist ORDER BY added_at ASC").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def watch_add(slug, name, instagram_url=None, youtube_url=None):
    from datetime import datetime, timezone

    conn = connect()
    conn.execute(
        "INSERT INTO watchlist (slug, name, instagram_url, youtube_url, youtube_channel_id, added_at) "
        "VALUES (?, ?, ?, ?, NULL, ?) ON CONFLICT(slug) DO UPDATE SET name = excluded.name, "
        "instagram_url = excluded.instagram_url, youtube_url = excluded.youtube_url, "
        "youtube_channel_id = CASE WHEN COALESCE(watchlist.youtube_url, '') = COALESCE(excluded.youtube_url, '') "
        "THEN watchlist.youtube_channel_id ELSE NULL END",
        (slug, name, instagram_url, youtube_url, datetime.now(timezone.utc).isoformat()),
    )
    conn.commit()
    conn.close()


def watch_remove(slug, keep_history=True):
    conn = connect()
    conn.execute("DELETE FROM watchlist WHERE slug = ?", (slug,))
    if not keep_history:
        conn.execute("DELETE FROM watch_snapshots WHERE slug = ?", (slug,))
    conn.commit()
    conn.close()


def watch_snapshots(slug):
    """An artist's pre-feature snapshots, oldest first (same columns as
    get_snapshots, minus what the watch list doesn't track)."""
    conn = connect()
    rows = conn.execute(
        "SELECT captured_at, youtube_views, youtube_subs, instagram_followers FROM watch_snapshots "
        "WHERE slug = ? ORDER BY captured_at ASC",
        (slug,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_snapshots(artist_id):
    """Every stored snapshot for an artist, oldest first (for the growth line)."""
    conn = connect()
    rows = conn.execute(
        "SELECT captured_at, youtube_views, youtube_subs, instagram_followers, "
        "spotify_listeners, spotify_streams, spotify_followers FROM snapshots "
        "WHERE artist_id = ? ORDER BY captured_at ASC",
        (artist_id,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ------------------------------------------------- accounts + play money --
# Play-money investing (see backend/play.py for the rules). No cash value.
def create_user(email, display_name, name_key, password_hash):
    """New user id, or "email" / "name" if that one is already taken."""
    conn = connect()
    try:
        if conn.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
            return "email"
        if conn.execute("SELECT 1 FROM users WHERE name_key = ?", (name_key,)).fetchone():
            return "name"
        conn.execute(
            "INSERT INTO users (email, display_name, name_key, password_hash, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (email, display_name, name_key, password_hash,
             datetime.now(timezone.utc).isoformat()),
        )
        row = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        conn.commit()
        return row["id"]
    finally:
        conn.close()


def get_user_by_email(email):
    conn = connect()
    row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    conn.close()
    return dict(row) if row else None


def create_session(token_hash, user_id, expires_at):
    conn = connect()
    conn.execute(
        "INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (?, ?, ?)",
        (token_hash, user_id, expires_at),
    )
    conn.execute("DELETE FROM sessions WHERE expires_at < ?",
                 (datetime.now(timezone.utc).isoformat(),))
    conn.commit()
    conn.close()


def get_session_user(token_hash):
    conn = connect()
    row = conn.execute(
        "SELECT u.* FROM sessions s JOIN users u ON u.id = s.user_id "
        "WHERE s.token_hash = ? AND s.expires_at > ?",
        (token_hash, datetime.now(timezone.utc).isoformat()),
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def delete_session(token_hash):
    conn = connect()
    conn.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))
    conn.commit()
    conn.close()


def all_artist_names():
    conn = connect()
    rows = conn.execute("SELECT name FROM artists").fetchall()
    conn.close()
    return [r["name"] for r in rows]


def get_user_by_name_key(name_key):
    conn = connect()
    row = conn.execute("SELECT * FROM users WHERE name_key = ?", (name_key,)).fetchone()
    conn.close()
    return dict(row) if row else None


def rename_user(user_id, display_name, name_key):
    conn = connect()
    conn.execute("UPDATE users SET display_name = ?, name_key = ? WHERE id = ?",
                 (display_name, name_key, user_id))
    conn.commit()
    conn.close()


def set_on_leaderboard(user_id, on):
    conn = connect()
    conn.execute("UPDATE users SET on_leaderboard = ? WHERE id = ?", (1 if on else 0, user_id))
    conn.commit()
    conn.close()


def delete_user(user_id):
    conn = connect()
    conn.execute("DELETE FROM investments WHERE user_id = ?", (user_id,))
    conn.execute("DELETE FROM confirmations WHERE user_id = ?", (user_id,))
    conn.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
    conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
    conn.commit()
    conn.close()


def week_artists(week_of):
    conn = connect()
    rows = conn.execute(
        "SELECT id, slug, name, invest_href, profile_href, instagram_url, is_featured FROM artists "
        "WHERE week_of = ? ORDER BY sort_order ASC",
        (week_of,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def confirmed_at(user_id, week_of):
    """When the user confirmed (locked) their picks for the week, or None."""
    conn = connect()
    row = conn.execute(
        "SELECT confirmed_at FROM confirmations WHERE user_id = ? AND week_of = ?",
        (user_id, week_of),
    ).fetchone()
    conn.close()
    return row["confirmed_at"] if row else None


def all_confirmations(user_id=None):
    """{(user_id, week_of): confirmed_at} for everyone (or one user)."""
    sql = "SELECT user_id, week_of, confirmed_at FROM confirmations"
    params = ()
    if user_id is not None:
        sql += " WHERE user_id = ?"
        params = (user_id,)
    conn = connect()
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    return {(r["user_id"], r["week_of"]): r["confirmed_at"] for r in rows}


def confirm_week(user_id, week_of):
    conn = connect()
    conn.execute(
        "INSERT INTO confirmations (user_id, week_of, confirmed_at) VALUES (?, ?, ?) "
        "ON CONFLICT (user_id, week_of) DO NOTHING",
        (user_id, week_of, datetime.now(timezone.utc).isoformat()),
    )
    conn.commit()
    conn.close()


def set_week_investments(user_id, week_of, stakes, new_started=None):
    """Replace a user's split for one week. stakes: {artist_id: dollars}.
    Picks that already existed keep their started_at; brand-new picks get
    `new_started` (set when the user had already confirmed, else None)."""
    now = datetime.now(timezone.utc).isoformat()
    conn = connect()
    old = {r["artist_id"]: r["started_at"] for r in conn.execute(
        "SELECT artist_id, started_at FROM investments WHERE user_id = ? AND week_of = ?",
        (user_id, week_of)).fetchall()}
    conn.execute("DELETE FROM investments WHERE user_id = ? AND week_of = ?", (user_id, week_of))
    for artist_id, amount in stakes.items():
        if amount > 0:
            conn.execute(
                "INSERT INTO investments (user_id, artist_id, week_of, amount, updated_at, started_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (user_id, artist_id, week_of, amount, now,
                 old[artist_id] if artist_id in old else new_started),
            )
    conn.commit()
    conn.close()


def all_investments(user_id=None):
    """Every stake (optionally one user's), with the investor's public name."""
    sql = ("SELECT i.user_id, i.artist_id, i.week_of, i.amount, i.started_at, u.display_name, "
           "u.on_leaderboard FROM investments i JOIN users u ON u.id = i.user_id")
    params = ()
    if user_id is not None:
        sql += " WHERE i.user_id = ?"
        params = (user_id,)
    conn = connect()
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def view_snapshots(artist_ids):
    """{artist_id: [(captured_at, youtube_views, instagram_followers,
    spotify_listeners, spotify_tracks), ...]} oldest first (the Q dollar
    growth inputs). spotify_tracks is {track_id: streams} or None."""
    import json
    out = {a: [] for a in artist_ids}
    if not artist_ids:
        return out
    marks = ", ".join("?" for _ in artist_ids)
    conn = connect()
    rows = conn.execute(
        f"SELECT artist_id, captured_at, youtube_views, instagram_followers, "
        f"spotify_listeners, spotify_tracks FROM snapshots "
        f"WHERE (youtube_views IS NOT NULL OR instagram_followers IS NOT NULL "
        f"OR spotify_listeners IS NOT NULL) "
        f"AND artist_id IN ({marks}) ORDER BY captured_at ASC",
        tuple(artist_ids),
    ).fetchall()
    conn.close()
    for r in rows:
        tracks = None
        if r["spotify_tracks"]:
            try:
                tracks = json.loads(r["spotify_tracks"])
            except ValueError:
                tracks = None
        out[r["artist_id"]].append(
            (r["captured_at"], r["youtube_views"], r["instagram_followers"],
             r["spotify_listeners"], tracks))
    return out


# --------------------------------------------------------------- API cache --
# Responses from rate-limited APIs (Spotify, Instagram, YouTube) are kept here
# so restarts / free-tier sleep don't trigger fresh calls, and so the last good
# answer can still be shown while a service is rate-limiting us.
def cache_get(key, max_age=None):
    """Cached payload for key if younger than max_age seconds (any age if None)."""
    import json, time
    try:
        conn = connect()
        row = conn.execute("SELECT payload, fetched_at FROM api_cache WHERE key = ?", (key,)).fetchone()
        conn.close()
    except Exception:  # noqa: BLE001 - a cache miss is never fatal
        return None
    if not row or (max_age is not None and time.time() - row["fetched_at"] > max_age):
        return None
    return json.loads(row["payload"])


def cache_put(key, payload):
    import json, time
    try:
        conn = connect()
        conn.execute(
            "INSERT INTO api_cache (key, payload, fetched_at) VALUES (?, ?, ?) "
            "ON CONFLICT(key) DO UPDATE SET payload = excluded.payload, fetched_at = excluded.fetched_at",
            (key, json.dumps(payload), time.time()),
        )
        conn.commit()
        conn.close()
    except Exception:  # noqa: BLE001
        pass


def pull_live():
    """Copy the live database's artists, snapshots and saved API responses
    into the local SQLite file (read-only on the live side). Lets local work
    and drafts show real data without calling Spotify/YouTube/Instagram.
    Then re-applies seed.py, so a draft week stays on top."""
    url = _live_database_url()
    if not url.startswith(("postgres://", "postgresql://")):
        raise SystemExit("No DATABASE_URL in .env to pull from.")
    live = _PgConn(url)
    artists = live.execute("SELECT * FROM artists").fetchall()
    snaps = live.execute(
        "SELECT a.slug, s.* FROM snapshots s JOIN artists a ON a.id = s.artist_id"
    ).fetchall()
    cache = live.execute("SELECT key, payload, fetched_at FROM api_cache").fetchall()
    live.close()

    local = _sqlite()
    local.executescript(SCHEMA)
    _migrate(local)
    fields = _ARTIST_FIELDS + ("youtube_channel_id",)
    cols = ", ".join(fields)
    vals = ", ".join(f":{f}" for f in fields)
    updates = ", ".join(f"{f} = excluded.{f}" for f in fields if f != "slug")
    for a in artists:
        local.execute(
            f"INSERT INTO artists ({cols}) VALUES ({vals}) ON CONFLICT(slug) DO UPDATE SET {updates}",
            {f: a.get(f) for f in fields},
        )
    ids = {r["slug"]: r["id"] for r in local.execute("SELECT id, slug FROM artists").fetchall()}
    pulled = {s["slug"] for s in snaps}
    for slug in pulled:  # replace, so pulling twice doesn't duplicate points
        local.execute("DELETE FROM snapshots WHERE artist_id = ?", (ids[slug],))
    for s in snaps:
        local.execute(
            "INSERT INTO snapshots (artist_id, captured_at, spotify_followers, spotify_popularity, "
            "youtube_subs, youtube_views, instagram_followers, instagram_views, "
            "lastfm_listeners, lastfm_playcount, spotify_listeners, spotify_streams, spotify_tracks) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (ids[s["slug"]], s["captured_at"], s["spotify_followers"], s["spotify_popularity"],
             s["youtube_subs"], s["youtube_views"], s["instagram_followers"],
             s.get("instagram_views"), s.get("lastfm_listeners"), s.get("lastfm_playcount"),
             s.get("spotify_listeners"), s.get("spotify_streams"), s.get("spotify_tracks")),
        )
    for c in cache:
        local.execute(
            "INSERT INTO api_cache (key, payload, fetched_at) VALUES (?, ?, ?) "
            "ON CONFLICT(key) DO UPDATE SET payload = excluded.payload, fetched_at = excluded.fetched_at",
            (c["key"], c["payload"], c["fetched_at"]),
        )
    local.commit()
    sync_seed(local)
    local.close()
    return len(artists), len(snaps), len(cache)

# ----------------------------------------------------- Instagram clicks ----
def record_ig_click(slug, user_id=None, visitor_id=None, source=None):
    """Save one click on an artist's Instagram link. A repeat from the same
    person on the same artist within 10 minutes isn't counted again."""
    now = datetime.now(timezone.utc)
    conn = connect()
    a = conn.execute("SELECT id FROM artists WHERE slug = ?", (slug,)).fetchone()
    if not a:
        conn.close()
        return False
    who, arg = ("user_id = ?", user_id) if user_id else ("visitor_id = ?", visitor_id)
    if arg:
        recent = conn.execute(
            f"SELECT 1 FROM ig_clicks WHERE artist_id = ? AND {who} AND clicked_at > ? LIMIT 1",
            (a["id"], arg, (now - timedelta(minutes=10)).isoformat()),
        ).fetchone()
        if recent:
            conn.close()
            return True
    conn.execute(
        "INSERT INTO ig_clicks (artist_id, user_id, visitor_id, source, clicked_at) VALUES (?, ?, ?, ?, ?)",
        (a["id"], user_id, (visitor_id or "")[:64] or None, (source or "")[:20] or None, now.isoformat()),
    )
    conn.commit()
    conn.close()
    return True


def ig_unlocked_slugs(user_id):
    """Slugs of every artist this user has clicked through to on Instagram."""
    conn = connect()
    rows = conn.execute(
        "SELECT DISTINCT a.slug FROM ig_clicks c JOIN artists a ON a.id = c.artist_id WHERE c.user_id = ?",
        (user_id,),
    ).fetchall()
    conn.close()
    return {r["slug"] for r in rows}


def ig_click_counts(week_of=None):
    """Per artist for a week: total clicks, different people, logged-in people."""
    week_of = week_of or latest_week()
    conn = connect()
    rows = conn.execute(
        "SELECT a.slug, a.name, COUNT(c.id) AS clicks, "
        "COUNT(DISTINCT COALESCE(CAST(c.user_id AS TEXT), c.visitor_id)) AS people, "
        "COUNT(DISTINCT c.user_id) AS players "
        "FROM artists a LEFT JOIN ig_clicks c ON c.artist_id = a.id "
        "WHERE a.week_of = ? GROUP BY a.id, a.slug, a.name, a.sort_order ORDER BY a.sort_order",
        (week_of,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


if __name__ == "__main__":
    import sys

    try:
        from dotenv import load_dotenv

        load_dotenv()
    except ImportError:
        pass

    if "--ig-clicks" in sys.argv:
        # Instagram clicks from the site this week (USE_LIVE_DB=1 for the live site).
        init_db()
        wk = latest_week()
        print(f"Instagram clicks from the site, week {wk}:")
        for r in ig_click_counts(wk):
            print(f"  {r['name']:<18} {r['clicks']:>4} clicks  {r['people']:>4} people  {r['players']:>4} players")
        sys.exit(0)

    if "--pull-live" in sys.argv:
        n_a, n_s, n_c = pull_live()
        print(f"Copied {n_a} artists, {n_s} snapshots and {n_c} saved API responses "
              f"from the live database into {DB_PATH}.")
        sys.exit(0)

    if "--publish" in sys.argv:
        week, added = publish_week()
        print(f"Published week {week}: added {added} artist(s); earlier weeks kept.")
    elif "--reseed" in sys.argv:
        reseed()
        print("Reseeded artists from backend/seed.py (all earlier weeks deleted)")
    else:
        init_db()
        print("Initialized " + ("Postgres (DATABASE_URL)" if using_postgres() else DB_PATH))
