"""Έλεγχος για νέα έκδοση στις εκδόσεις (Releases) του GitHub."""
from __future__ import annotations

import json
import re
import urllib.request

from . import __version__

REPO = "bdimitriou/TOPOmap-WebGIS-ktimatologio"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
PAGE = f"https://github.com/{REPO}/releases/latest"


def parse_version(s: str) -> tuple[int, ...]:
    nums = re.findall(r"\d+", s or "")
    return tuple(int(x) for x in nums[:3]) or (0,)


def is_newer(remote: str, local: str = __version__) -> bool:
    return parse_version(remote) > parse_version(local)


def latest(timeout: float = 5.0) -> dict | None:
    """Επιστρέφει {'version', 'url', 'notes'} αν υπάρχει νεότερη έκδοση, αλλιώς None. Σιωπηλό σε σφάλμα δικτύου."""
    try:
        req = urllib.request.Request(API, headers={"Accept": "application/vnd.github+json",
                                                   "User-Agent": f"stoixeia-simeiou/{__version__}"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            d = json.load(r)
    except Exception:
        return None
    tag = d.get("tag_name", "")
    if not is_newer(tag):
        return None
    return {"version": tag.lstrip("vV"), "url": d.get("html_url") or PAGE, "notes": d.get("body") or ""}
