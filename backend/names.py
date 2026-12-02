"""Display-name safety check for Q dollars accounts.

Display names are public (leaderboard), so sign-up refuses names that are
profane, sexual, hateful, or that pose as the site or a featured artist.

How a name is checked:
1. Lowercased, common number swaps undone (0->o, 1->i, 3->e, 4->a, 5->s,
   7->t, 8->b, 9->g), and the spaces / dots / dashes / underscores removed,
   so "f.u.c.k" and "5h1t" are caught.
2. BLOCK_ANYWHERE terms are matched inside the whole squashed name, with
   stretched letters allowed ("fuuuck"). Only terms that don't hide inside
   ordinary words go here.
3. BLOCK_WORDS are short terms that DO hide inside normal words ("ass" in
   "Cassidy", "cock" in "Hancock"), so they only count as a whole word
   (a space/dot/dash/underscore-separated part) or as the whole name.
4. RESERVED words (site, staff) and the names of artists on the site.

No list is perfect. If one slips through, rename or hide it:
    python -m backend.play --rename "Old Name" "New Name"
    python -m backend.play --hide "Name"      (off the leaderboard)
"""

import re

_LEET = str.maketrans({"0": "o", "1": "i", "3": "e", "4": "a", "5": "s",
                       "7": "t", "8": "b", "9": "g"})
_SEP = re.compile(r"[\s._-]+")

# Matched anywhere in the squashed name.
BLOCK_ANYWHERE = [
    # profanity
    "fuck", "fuk", "fck", "shit", "bitch", "cunt", "bastard", "motherf", "asshole",
    "dumbass", "jackass", "bullshit", "wanker", "twat", "prick",
    # sexual
    "pussy", "penis", "vagina", "dildo", "blowjob", "handjob", "rimjob", "jizz",
    "porn", "milf", "horny", "whore", "slut", "orgasm", "boob", "erection",
    "masturb", "fellat", "cumshot", "creampie", "hentai", "onlyfans", "nudes",
    "pedophil", "paedo", "molest", "incest", "bestial",
    # slurs and hate
    "nigger", "nigga", "niggr", "faggot", "retard", "tranny", "shemale",
    "wetback", "kkk", "hitler", "nazi", "heilh", "siegheil", "whitepower",
    "iabb",  # "1488" after the number swaps
    "killallthe", "gaschamber",
    # self-harm / threats
    "killyourself", "neckyourself",
]

# Only matched as a whole word or the whole name.
BLOCK_WORDS = [
    "ass", "arse", "cock", "dick", "dik", "tit", "tits", "titty", "cum", "sex",
    "sexy", "nude", "naked", "anal", "anus", "rape", "raped", "rapist", "pedo",
    "fag", "fags", "dyke", "kike", "spic", "chink", "gook", "coon", "beaner",
    "jap", "paki", "negro", "homo", "hoe", "hoes", "thot", "kill", "kys",
]

# Can't pose as the site, its staff, or the system.
RESERVED = [
    "quigley", "quigleydiscovery", "qdiscovery", "admin", "administrator",
    "moderator", "mod", "mods", "staff", "official", "support", "owner",
    "system", "root", "null", "undefined", "anonymous",
]
RESERVED_ANYWHERE = ["quigley", "moderator"]


def _stretch(term):
    """Regex that also matches stretched letters: fuck -> f+u+c+k+."""
    return re.compile("".join(re.escape(c) + "+" for c in term))


_ANYWHERE_RE = [_stretch(t) for t in BLOCK_ANYWHERE + RESERVED_ANYWHERE]
_WORD_RE = [re.compile("^" + _stretch(t).pattern + "$") for t in BLOCK_WORDS + RESERVED]


def _squash(s):
    return _SEP.sub("", s.lower().translate(_LEET))


def _words(s):
    return [w for w in _SEP.split(s.lower().translate(_LEET)) if w]


def name_problem(name, artist_names=()):
    """None if the display name is OK, else a short reason (for logs only;
    the visitor just sees a general "not allowed" message)."""
    squashed = _squash(name)
    for rx in _ANYWHERE_RE:
        if rx.search(squashed):
            return "blocked term"
    for part in _words(name) + [squashed]:
        for rx in _WORD_RE:
            if rx.match(part):
                return "blocked word"
    for artist in artist_names:
        if artist and _squash(artist) == squashed:
            return "artist name"
    return None
