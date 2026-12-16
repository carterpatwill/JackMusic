"""Seed data for the current week's drop.

Ported from the original design mockup. This is the real artist roster;
the weekly stats (followers, popularity, subs) are NOT stored here — those
are fetched live by refresh.py and written to the `snapshots` table.

To publish a new week: set CURRENT_WEEK (the drop's Tuesday, e.g.
"2026-12-15"; weeks up to 2026-12-07 are keyed by their Monday and shown as
the Tuesday) / CURRENT_WEEK_LABEL, replace ARTISTS
with the new week's five (new slugs), then run `python -m backend.db --publish`
and click Refresh in the UI. Earlier weeks stay in the database and show up in
the archive (/archive.html). (`--reseed` wipes every week; avoid it once there
is history you want to keep.)
"""

CURRENT_WEEK = "2026-12-15"
CURRENT_WEEK_LABEL = "Week of Dec 15, 2026"

# Site-level brand images (not tied to one artist)
HERO_IMAGE = "4f12d7bf223e102db5eb1f722bebd02e.jpg"
BRAND_PHOTO = "d4e881bc38b26d497b3aafd9849b9d15.jpg"

# Font stacks used for each artist's name (fonts live in /assets)
_FONTS = {
    "armyrust": "'ArmyRust', 'Archivo Black', sans-serif",
    "papernotes": "'Papernotes', 'Archivo Black', sans-serif",
    "adventure": "'Adventure', 'Archivo Black', sans-serif",
    "vintage2": "'Vintage2', 'Archivo Black', sans-serif",
    "sorean": "'Sorean', 'Archivo Black', sans-serif",
}

# DRAFT (week of Dec 15): blurbs, photos, fonts, reels still to come.
ARTISTS = [
    {
        "slug": 'elzzz',
        "name": 'Elzzz',
        "tag": 'Alternative Rap',
        "tag_color": "#2F7A1A",
        "tag_bg": "rgba(79,145,48,0.16)",
        "bio": "Nigerian Irish rapper Elzzz is taking the Irish drill scene by storm. He works often with Dublin rapper Travy. Their joint album Doghouse went to No. 1 in Ireland in 2024, and the two teamed up with Fred again.. on the 2026 single DID IT AGAIN. He's killing it on Instagram right now with his visuals for Can't Bite This and the single before it, shot in black and white with traditional Irish scenes in the background.",
        "spotify_id": '0fGy9jPiPxcaoXHpQnjPy7',
        "youtube_url": 'https://www.youtube.com/watch?v=mQLSzKbbuXg',
        "instagram_url": "https://www.instagram.com/elzzzino/",
        "card_photo": "profile-photos/elzzz-1.jpg",
        "title_font": _FONTS["sorean"],  # TODO font
        "profile_href": "/artist-elzzz.html",
        "invest_href": "/invest.html?artist=elzzz",
        "is_featured": 1,
        "sort_order": 0,
    },
    {
        "slug": 'reale',
        "name": 'Reale',
        "tag": 'Hyperpop / Electronic Rap',
        "tag_color": "#2F7A1A",
        "tag_bg": "rgba(79,145,48,0.16)",
        "bio": "Hyperpop duo Reale is taking over the underground. They've been leaning into iPhone 5 style content that gives their posts a retro 2010s feel to match their music. They've been killing it at live shows and getting great content from them, and they're building a cult-like fanbase online. If you know, you know.",
        "spotify_id": '1C2ZMwBLrg1Y7bTNaMluXH',
        "youtube_url": None,
        "instagram_url": "https://www.instagram.com/rea___le/",
        "card_photo": "profile-photos/reale-1.jpg",
        "title_font": _FONTS["sorean"],  # TODO font
        "profile_href": "/artist-reale.html",
        "invest_href": "/invest.html?artist=reale",
        "is_featured": 0,
        "sort_order": 1,
    },
    {
        "slug": 'xella-red',
        "name": 'Xella Red',
        "tag": 'Experimental Hip-Hop/Rap',
        "tag_color": "#2F7A1A",
        "tag_bg": "rgba(79,145,48,0.16)",
        "bio": "Xella Red's music video for \"I Don't Feel Safe\" is what caught my attention. She's very experimental with her music, mixing rage with some hyperpop, and the SoundCloud influence is definitely there, but her flow stays super laid back. She could captivate a lot of different audiences. I could see her career taking off very quickly. She's obviously very talented, and her style, her music and her whole aesthetic fit what's popular right now. I see her getting a lot bigger very soon.",
        "spotify_id": '1L0cXYzWFWoPTyKLHRtORm',
        "youtube_url": 'https://www.youtube.com/channel/UCojsxBfjySkTn719X5c6ZKQ',
        "instagram_url": "https://www.instagram.com/xellared/",
        "card_photo": "profile-photos/xella-red-1.jpg",
        "title_font": _FONTS["sorean"],  # TODO font
        "profile_href": "/artist-xellared.html",
        "invest_href": "/invest.html?artist=xella-red",
        "is_featured": 0,
        "sort_order": 2,
    },
    {
        "slug": 'victoria',
        "name": 'V!ctoria',
        "tag": 'R&B / Rap',
        "tag_color": "#2F7A1A",
        "tag_bg": "rgba(79,145,48,0.16)",
        "bio": "V!ctoria is an R&B and rap artist with an incredible voice. Her two most streamed songs, Let me go and Petrichor, came out in 2021. She has been consistent about releasing music ever since, and it's paying off now. Her new single \"Late to the Party\" is a banger. Go listen now so you can say you heard it first.",
        "spotify_id": '1TIGLYKA8kApefnVSPuhWS',
        "youtube_url": 'https://www.youtube.com/watch?v=H4M38RAFsLs',
        "instagram_url": "https://www.instagram.com/imvxctoria/",
        "card_photo": "profile-photos/victoria-1.jpg",
        "title_font": _FONTS["sorean"],  # TODO font
        "profile_href": "/artist-victoria.html",
        "invest_href": "/invest.html?artist=victoria",
        "is_featured": 0,
        "sort_order": 3,
    },
    {
        "slug": 'paris-houston',
        "name": 'Paris Houston',
        "tag": 'Hip-Hop/Rap',
        "tag_color": "#2F7A1A",
        "tag_bg": "rgba(79,145,48,0.16)",
        "bio": "Paris Houston's third single, Miss Moore (so different) with Abby Moskow, caught on fast on Instagram. His streaming numbers are still small, but that won't last long if he keeps releasing music consistently. Miss Moore is a banger, and he could easily work with artists across rap and R&B. He also puts a signature art piece in all of his Instagram posts, so you know it's him the moment you see it.",
        "spotify_id": '6wnVnc6eIsto4v4VxifMov',
        "youtube_url": 'https://www.youtube.com/watch?v=Srey4XR6GJQ',
        "instagram_url": "https://www.instagram.com/parishouston_/",
        "card_photo": "profile-photos/paris-houston-1.jpg",
        "title_font": _FONTS["sorean"],  # TODO font
        "profile_href": "/artist-parishouston.html",
        "invest_href": "/invest.html?artist=paris-houston",
        "is_featured": 0,
        "sort_order": 4,
    },
]

# The 5 Instagram reels in each artist's phone on the homepage (post codes,
# from instagram.com/reel/<code>/). Hand-picked: about the music (releases,
# music videos, live), different songs where possible, and checked to play on
# other sites (Instagram blocks embedding reels that use licensed music; those
# show only "Watch on Instagram"; and some wide videos get Instagram's "View
# more on Instagram" band drawn across the video, so look at each one at
# instagram.com/reel/<code>/embed in a ~326px-wide frame). Keep earlier weeks' entries; add the new
# week's artists. An artist missing here gets their top 5 reels by views.
MUSIC_REELS = {
    "kid-apollo": ["DDHzM2QM1-a", "DYzvB2nI3ZX", "DGyUWg3sSdp", "DWPCZ97CP5P", "DeZracvotyx"],
    "lost-coop": ["DXkUEfXESco", "DXrM1dyEShK", "DVqtdlPke4h", "DaLwscGOpis", "DWOjl1fRiAA"],
    "kadockartel": ["DfjJZ6EA_7L", "DgVsK52A_OP", "DeNEJFHA6Fa", "DdUbb7-gchX", "DdmcUSHAbo9"],
    "scotty-apex": ["DaViB-bB9e4", "DYoHH_rMkHy", "DSsIUu3kZF1", "DfKp7pyh2oa", "DW4IEEMGBGq"],
    "heartbleeder": ["DerNrWiiqFO", "DeZ3073iE9X", "Dc6pUxcCVTC", "DdhRiX6KPEN", "DdI9UiviPe4"],
    "gerald-wicks": ["DdhHESspMsb", "DgQN_6DPpMh", "DehLGdgN4ZK", "DdtwaJRx33I", "Ddmeu9DOFG1", "DggZwKZxeC1"],
    "icxn": ["DgTO1g7NQKg", "DgRJFMttCjI", "De7S61_Na-w", "DfuAbYctnT-", "DfP44DENEZz"],
    "drizzz": ["DgKGw98RMOW", "Dgar21NxsXr", "DgPTBrRRvcJ", "Dge0KFsxcWF"],
    "elm-jack": ["De-F1S_MHDY", "DgA3-kJMEBz", "Dgfnju2RJd0", "DgiLNaux1pK", "DfvGKcnsNEi"],
    "mynameisntjmack": ["Df-SVeEyrQV", "DfYEHLLBnKj", "Dgf1z83yg9x", "DgE6WUQBWow", "Dfh-Lw0Bpf4"],
    # Week of Dec 15, from the owner's "Quigley Discovery" saved folder; each checked to
    # play at /embed; Dec 16 the owner replaced the picks with no saved video.
    # Left out (no video file from Instagram, likely licensed audio): Xella Red
    # DgQm4MXPjeL + Dect6OsPAJg, Paris Houston DfgCZUuAi97 + DgdbL2nSET6, Elzzz
    # DgWJkBeIzWI. Elzzz's DZXw9JPt-BR / DYz1jNlN2JG are Travy's posts. Reale's
    # DfXqd37P3HN / Df3GFmZgc4j are older than his last 100 posts: the refresh pages
    # back for them once these picks are live. Elzzz's last two are Travy's posts
    # (DIDITAGAIN with Elzzz), so they have no saved video of their own.
    "xella-red": ["DesDsOmPCEs", "DfuvJ_qPWHj", "DUJDgyhjiiJ", "DYX0Y5ZPPuF", "DgYev0pvhnf"],
    "victoria": ["Ddt1hMzAQWd", "DecT7pyADl_", "DfNezgigpUj", "Dfe_ijFA9DY", "DYXOB6-g1tk"],
    "reale": ["DgYQp8htyF0", "DgyUHutTObM", "DgLzlNfAr_U", "DftDyfOOM22", "DfXqd37P3HN", "Df3GFmZgc4j"],
    "paris-houston": ["DZMe1vjBS0F", "DfRM5YDh71e", "DZvTG-RPAts", "DfgBey8BQiY", "DgTiAbQh-jV"],
    "elzzz": ["DfX1qz9x3r_", "DgD3Atzo93L", "DgRKgfFI0tk", "Dg-nRwwIxPM"],
}

# A reel to show first in the homepage feed, ahead of the most-viewed order.
# Only reels that play on other sites: check instagram.com/reel/<code>/embed
# first (Lost Coop's 'in the hills' reel, Dde2e1iuqP_, only shows "Watch on
# Instagram", so it's left out).
FIRST_REELS = {"elzzz": "DgRKgfFI0tk", "gerald-wicks": "DggZwKZxeC1", "mynameisntjmack": "Df-SVeEyrQV", "elm-jack": "De-F1S_MHDY", "drizzz": "DgKGw98RMOW"}

# Songs on each artist's record player (profile pages), on top of what the site
# picks on its own (their most-viewed songs on YouTube, then newest): "add"
# titles go first, "drop" titles come off. Titles as Apple spells them; case,
# punctuation and "(feat. ...)" ignored. Takes effect at the next scheduled
# refresh (drops at once).
SONG_PICKS = {
    "kid-apollo": {"add": ["river", "i let the sun back in"]},
    "lost-coop": {"add": ["in the hills"], "drop": ["save me"]},
    "kadockartel": {"add": ["Kiss N Tell"]},
    "scotty-apex": {"add": ["ESCAPE THE FATE Pt. 2"]},
    "heartbleeder": {"add": ["piss off"]},
    "gerald-wicks": {"add": ["CHOOSE YOU", "Here we go again", "No Better", "Something2u", "Radio Silence", "Talk Nice", "I get it, i get it"]},
    "icxn": {"add": ["Tenki", "Mummy's Prayer", "Pic more"]},
    "drizzz": {"add": ["SMOKE", "Who's Dat!"]},
    "elm-jack": {"add": ["walk u home", "2010 SOUR DIESEL"]},
    "elzzz": {"add": ["Can't Bite This"]},
    "reale": {"add": ["mona"]},
    "victoria": {"add": ["late to the party"]},
}

# YouTube music videos behind the profile top and other pages' sections
# (bg-video.js), by video id (youtube.com/watch?v=<id>). The first plays on
# the artist's profile; other pages pick from all of them. An artist missing
# here gets their most-viewed uploads titled as a music video from the last
# 18 months (older ones are left out). Keep earlier weeks' entries.
BG_VIDEOS = {
    "kid-apollo": ["mJQ9tx_WJA4", "P09joY1-Zb8"],   # i let the sun back in, river
    "heartbleeder": ["syJbCNgYo_E"],                 # piss off (feat. N4T)
    "kadockartel": ["VQWRP6Prse0"],                  # Kiss N Tell
    "scotty-apex": ["kKzkEpIrgyA"],                  # ESCAPE THE FATE PT. 2
    "gerald-wicks": ["oQpRYj7plio"],
    "icxn": ["oNcLj9DoPzQ"],
    "drizzz": ["Q3c6uBkuckY"],                       # SMOKE
    "elm-jack": ["drk_GyOBRDo"],                     # walk u home
    "paris-houston": ["Srey4XR6GJQ"],                # Miss Moore (so different)
    "elzzz": ["BigGXoq5Hh4", "fws2vEyH0Qs"],         # DID IT AGAIN (Travy, ft. Fred again..), Can't Bite This visualiser
    "xella-red": ["zN-4M4cKUmY"],                    # I Don't Feel Safe
    "victoria": ["H4M38RAFsLs"],                     # late to the party
}

# Each artist's Apple Music artist id (music.apple.com/us/artist/<name>/<id>),
# so the record player gets their full catalog. Checked by matching their Apple
# releases to their Spotify ones (several share a name with other acts). Keep
# earlier weeks' entries; add the new week's artists.
APPLE_MUSIC_IDS = {
    "kid-apollo": 1296091045, "lost-coop": 1483788180, "kadockartel": 1709670203,
    "scotty-apex": 1094752333, "heartbleeder": 1862162501, "arze": 1811294417,
    "doov": 1356315240, "ian-bolen": 1502953579, "themba": 1645549963, "tomb": 1508561866,
    "gerald-wicks": 1238738941, "icxn": 1773203676, "elm-jack": 1790049425, "drizzz": 1809611049,
    "elzzz": 1514815109, "xella-red": 1520409847, "paris-houston": 1740888864,
    "reale": 1836227793,  # not yet confirmed as the right artist
    "victoria": 1560596514,  # confirmed: same songs as her Spotify
}

# Q Dollars market tickers (the short symbol on the market board and in
# portfolios). Keep earlier weeks' entries; an artist missing here gets the
# first letters of their name.
# Hand-checked merch / ticket links, from each artist's own link page. Add or
# update after checking (every artist, any week). Missing = "Coming soon".
# Last checked 2026-12-09: only these three had anything real.
LINKS = {
    "icxn": {"tickets_url": "https://dice.fm/event/8v3ddw-icxn-16th-feb-colours-hoxton-london-tickets"},  # Colours Hoxton, London, 2027-02-16
    "elm-jack": {"merch_url": "https://www.elmjackelmjack.com/shop"},
    "mynameisntjmack": {"merch_url": "https://www.urbanoutfitters.com/shop/hybrid/mynameisntjmack-mynameisnt-limited-lp?color=050"},
}

TICKERS = {
    "kid-apollo": "APLO", "lost-coop": "COOP", "kadockartel": "KADO",
    "scotty-apex": "APEX", "heartbleeder": "HBLD", "arze": "ARZE",
    "doov": "DOOV", "ian-bolen": "BOLN", "themba": "THMB", "tomb": "TOMB",
    "gerald-wicks": "GRLD", "icxn": "ICXN", "elm-jack": "ELMJ", "drizzz": "DRZZ",
    "elzzz": "ELZZ", "reale": "REAL", "xella-red": "XRED", "victoria": "VCTR", "paris-houston": "PRIS",
}
