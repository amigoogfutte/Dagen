"""Finder den sag i JCF Timer, der hører til en adresse. Sagerne bliver kun læst.

Samme regler ligger i www/index.html (findSag), så appen også kan gøre det uden forbindelse.
tests/sager.json prøver begge udgaver.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

_FORKORT = {"gl": "gammel", "sdr": "sønder", "ndr": "nørre", "skt": "sankt", "alle": "alle"}
# Ord, der gerne står omkring et sagsnummer: "det er sag nummer 2026 streg 101".
_NUMMER_ORD = {
    "sag", "sagen", "sags", "sagsnummer", "sagsnummeret", "sagnummer", "sagsnr", "sagnr", "nummer", "nr", "det", "er", "var",
    "på", "med", "har", "streg", "bindestreg", "minus", "skråstreg",
}
_CIFRE = {"nul": "0", "en": "1", "et": "1", "to": "2", "tre": "3", "fire": "4", "fem": "5", "seks": "6", "syv": "7", "otte": "8", "ni": "9"}
_LEJLIGHED = re.compile(r"\b(st|\d{1,2})(?: sal)? (tv|th|mf)\b")


def laes(fil: Path) -> list[dict]:
    """Brugerens sager fra JCF Timers fil. Tom liste, hvis JCF Timer ikke er der."""
    try:
        d = json.loads(fil.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    ud = []
    for rid, r in d.items() if isinstance(d, dict) else ():
        if isinstance(r, dict) and r.get("kind") == "sag" and not r.get("deleted"):
            bf = str(r.get("bf") or "").strip()
            ud.append({
                "id": r.get("id") or rid,
                "nr": str(r.get("nr") or "").strip(),
                "adresse": str(r.get("adresse") or "").strip(),
                "tekst": str(r.get("overskrift") or "").strip(),
                "bf": "CIVICA" if bf == "CIV" else bf,
                "lukket": bool(r.get("arkiveret")),
            })
    return ud


def _ren(s: str) -> str:
    s = str(s or "").lower().replace("é", "e").replace("aa", "å").replace("til venstre", "tv").replace("til højre", "th")
    return re.sub(r"[^a-z0-9æøå]+", " ", s).strip()


def _del(s: str) -> tuple[str, str, str]:
    """"Storkelykken 131, 2. tv" -> ("storkelykken", "131", "2 tv")."""
    r = _ren(s)
    m = re.match(r"^([^\d]+?) ?(\d+) ?([a-hj-zæøå](?= |$))?", r)  # "131 i Langeskov" er ikke 131 I
    if not m:
        return "", "", ""
    gade = "".join(_FORKORT.get(o, o) for o in m.group(1).split())
    lej = _LEJLIGHED.search(r[m.end():])
    return gade, m.group(2) + (m.group(3) or ""), " ".join(lej.groups()) if lej else ""


def _afstand(a: str, b: str) -> int:
    """Hvor mange bogstaver der skal rettes, for at a bliver til b."""
    forrige = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        nu = [i]
        for j, y in enumerate(b, 1):
            nu.append(min(forrige[j] + 1, nu[j - 1] + 1, forrige[j - 1] + (x != y)))
        forrige = nu
    return forrige[-1]


def nummer(sted: str) -> str:
    """Cifrene, hvis der er sagt et sagsnummer og ikke en adresse.

    Siri kan skrive 1482 som "1482", "1.482", "14 82" eller "et fire otte to".
    """
    ord_ = [_CIFRE.get(o, o) for o in _ren(sted).split()]
    if not any(o.isdigit() for o in ord_):
        return ""
    if all(o.isdigit() or o in _NUMMER_ORD for o in ord_):
        return "".join(o for o in ord_ if o.isdigit())
    # "Sag 1482 på Storkelykken" og "1482 Storkelykken"
    m = re.match(r"(?:(?:det er |på )?(?:sag|sagen|sagsnummer|sagsnr)(?: nummer| nr)? )?(\d[\d ]*\d)(?= |$)", _ren(sted))
    return m.group(1).replace(" ", "") if m else ""


def find(sted: str, sager: list[dict]) -> tuple[dict | None, int]:
    """Returnerer (sagen, hvis der kun er én der passer; hvor mange åbne sager der passer).

    Er der sagt et sagsnummer, skal det passe helt. Ellers er det adressen: husnummeret skal være det samme. Vejnavnet må have én stavefejl for hver fem bogstaver.
    """
    aabne = [s for s in sager if not s["lukket"]]
    if n := nummer(sted):
        # Et sagsnummer er ikke til at tage fejl af, så her må sagen også gerne være afsluttet.
        paa_nr = [s for s in sager if re.sub(r"\D", "", s["nr"]) == n]
        paa_nr = [s for s in paa_nr if not s["lukket"]] or paa_nr
        return (paa_nr[0] if len(paa_nr) == 1 else None), len(paa_nr)
    gade, nr, lej = _del(sted)
    if not gade:
        return None, 0
    hits = []
    for s in aabne:
        g, n, l = _del(s["adresse"])
        if n != nr or not g or (lej and l and lej != l):
            continue
        fejl = _afstand(gade, g)
        if fejl <= max(1, min(len(g), len(gade)) // 5):
            hits.append((fejl, not (lej and l == lej), s))
    if not hits:
        return None, 0
    bedst = min(h[:2] for h in hits)
    hits = [h[2] for h in hits if h[:2] == bedst]
    return (hits[0] if len(hits) == 1 else None), len(hits)
