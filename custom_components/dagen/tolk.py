"""Tolker det, der bliver sagt til Siri: sted, tid og materialer.

Ren tekstbehandling uden Home Assistant, så den kan testes for sig.
"""

from __future__ import annotations

import re

_SMAA = {
    "nul": 0, "en": 1, "et": 1, "én": 1, "ét": 1, "to": 2, "tre": 3, "fire": 4, "fem": 5, "seks": 6, "syv": 7,
    "otte": 8, "ni": 9, "ti": 10, "elleve": 11, "tolv": 12, "tretten": 13, "fjorten": 14, "femten": 15,
    "seksten": 16, "sytten": 17, "atten": 18, "nitten": 19,
}
_TIERE = {
    "tyve": 20, "tredive": 30, "fyrre": 40, "halvtreds": 50, "tres": 60, "halvfjerds": 70, "firs": 80, "halvfems": 90,
}
_TAL = {**_SMAA, **_TIERE, "hundrede": 100, "halvanden": 1.5, "halvandet": 1.5}
for _t, _v in _TIERE.items():
    for _e, _w in (("en", 1), ("to", 2), ("tre", 3), ("fire", 4), ("fem", 5), ("seks", 6), ("syv", 7), ("otte", 8), ("ni", 9)):
        _TAL[f"{_e}og{_t}"] = _v + _w


def tal(ord_: str) -> float | None:
    """Ét ord eller tal: "4", "1,5", "fire", "halvanden", "femogtyve"."""
    o = ord_.lower().strip(".,")
    if re.fullmatch(r"\d+(?:[.,]\d+)?", o):
        return float(o.replace(",", "."))
    return _TAL.get(o)


def fmt(t: float) -> str:
    """2.5 -> "2,5"."""
    return f"{t:.2f}".rstrip("0").rstrip(".").replace(".", ",")


# ---------------------------------------------------------------- sted

_STED_FYLD = re.compile(
    r"^(?:(?:nu|så|og|øh|altså|ja|i dag)\b[\s,]*)*"
    r"(?:(?:har jeg|jeg har|jeg)\s+(?:lige\s+)?(?:været|arbejdet|var|er)\s+)?"
    r"(?:(?:henne|ude|ovre|nede|oppe|hjemme|inde)\s+)?(?:(?:på|i|ved|hos|til)\s+)?",
    re.IGNORECASE,
)


def sted(tekst: str) -> str:
    """"Jeg har været på Rønningevej 12." -> "Rønningevej 12"."""
    s = re.sub(r"\s+", " ", str(tekst or "")).strip(" .,!")
    kort = _STED_FYLD.sub("", s, count=1).strip(" .,!")
    s = kort or s
    return (s[:1].upper() + s[1:])[:200]


# ---------------------------------------------------------------- tid

def _klokkeslaet(s: str) -> float | None:
    """"7", "7.30", "halv otte", "kvart over ni", "kvart i ti" -> timer efter midnat."""
    s = re.sub(r"\b(klokken|kl)\b\.?", " ", s).strip(" .,")
    m = re.fullmatch(r"(\d{1,2})[.:](\d{2})", s)
    if m:
        t, mi = int(m.group(1)), int(m.group(2))
        return t + mi / 60 if t < 25 and mi < 60 else None
    if s.startswith("halv ") and (t := tal(s[5:])):
        return t - 0.5
    if s.startswith("kvart over ") and (t := tal(s[11:])) is not None:
        return t + 0.25
    if s.startswith("kvart i ") and (t := tal(s[8:])):
        return t - 0.25
    t = tal(s) if " " not in s else None
    return t if t is not None and t < 25 else None


def tid(tekst: str, hel_dag: float = 7.75) -> float | None:
    """Timer som kommatal, eller None hvis det ikke kan forstås.

    Forstår fx "1,5 time", "halvanden time", "to en halv", "tre kvarter", "en time og 20 minutter",
    "1:30", "hele dagen" og "fra 7 til halv ti".
    """
    t = _tid(tekst, hel_dag)
    return round(t, 2) if t is not None and 0 < t <= 24 else None


def _tid(tekst: str, hel_dag: float) -> float | None:
    s = re.sub(r"\s+", " ", str(tekst or "").lower()).strip(" .,!")
    s = re.sub(r"(\d)\s*½", r"\1 en halv", s).replace("½", "en halv")
    if not s:
        return None
    if re.search(r"\b(hel|hele)\b.*dag", s):
        return hel_dag

    m = re.search(r"\b(?:fra\s+)?((?:halv |kvart over |kvart i |klokken |kl\.? )*[\wæøå.:]+)\s+(?:til|-|–)\s+(.+)$", s)
    if m:
        a, b = _klokkeslaet(m.group(1)), _klokkeslaet(m.group(2))
        if a is not None and b is not None:
            if b <= a:
                b += 12
            return b - a if b > a else None

    m = re.search(r"\b(\d{1,2}):(\d{2})\b", s)
    if m and int(m.group(2)) < 60:
        return int(m.group(1)) + int(m.group(2)) / 60
    # "1.30" er en time og 30 minutter, men "1.25", "1.50" og "1.75" er kommatal.
    m = re.search(r"\b(\d{1,2})\.(\d{2})\b", s)
    if m and m.group(2) in ("10", "15", "20", "30", "40", "45"):
        return int(m.group(1)) + int(m.group(2)) / 60

    if re.search(r"\b(trekvart|tre kvart)\b", s):
        s = re.sub(r"\b(trekvart|tre kvart)\b", "tre kvarter", s)
    ord_ = [o for o in re.findall(r"\d+(?:[.,]\d+)?|[a-zæøåé]+", s)]
    timer = 0.0
    fundet = False
    vent: float | None = None  # et tal, hvis enhed ikke er kommet endnu
    har_timer = False
    for i, o in enumerate(ord_):
        naeste = ord_[i + 1] if i + 1 < len(ord_) else ""
        if o in ("time", "timer", "timers", "t"):
            if vent is not None:
                timer += vent
                fundet = True
            har_timer, vent = True, None
        elif o in ("minut", "minutter", "minutters", "min"):
            if vent is not None:
                timer += vent / 60
                fundet = True
            vent = None
        elif o in ("kvarter", "kvarters", "kvart"):
            timer += (vent if vent is not None else 1) / 4
            fundet, vent = True, None
        elif o in ("halv", "halvt"):
            # "en halv" alene er 0,5. "to en halv", "to og en halv" og "en time og en halv" lægger 0,5 til.
            vent = (vent or 0) + 0.5
        elif (v := tal(o)) is not None:
            if o in ("en", "et", "én", "ét") and naeste in ("halv", "halvt"):
                continue
            if vent is not None:
                timer += vent
                fundet = har_timer = True
            vent = v
    if vent is not None:
        # Et tal uden enhed: efter "1 time" er det minutter ("1 time 30"), ellers timer.
        timer += vent / 60 if har_timer and vent >= 5 else vent
        fundet = True
    return timer if fundet else None


def tid_tekst(t: float | None) -> str:
    if t is None:
        return ""
    return f"{fmt(t)} {'time' if t < 2 else 'timer'}"


# ---------------------------------------------------------------- materialer

_ENHEDER = {
    "kasse": "kasse", "kasser": "kasse", "pakke": "pakke", "pakker": "pakke", "rulle": "rulle", "ruller": "rulle",
    "pose": "pose", "poser": "pose", "spand": "spand", "spande": "spand", "bøtte": "bøtte", "bøtter": "bøtte",
    "tube": "tube", "tuber": "tube", "dåse": "dåse", "dåser": "dåse", "æske": "æske", "æsker": "æske",
    "plade": "plade", "plader": "plade", "patron": "patron", "patroner": "patron", "bundt": "bundt", "bundter": "bundt",
    "sæk": "sæk", "sække": "sæk", "ark": "ark", "sæt": "sæt", "par": "par", "flaske": "flaske", "flasker": "flaske",
    "stk": "stk", "styk": "stk", "styks": "stk", "stykke": "stk", "stykker": "stk",
    "meter": "m", "m": "m", "liter": "l", "l": "l", "kilo": "kg", "kg": "kg",
    "kvadratmeter": "m²", "m2": "m²", "m²": "m²",
}
_FLERTAL = {
    "kasse": "kasser", "pakke": "pakker", "rulle": "ruller", "pose": "poser", "spand": "spande", "bøtte": "bøtter",
    "tube": "tuber", "dåse": "dåser", "æske": "æsker", "plade": "plader", "patron": "patroner", "bundt": "bundter",
    "sæk": "sække", "flaske": "flasker",
}
_INTET = re.compile(
    r"^(?:nej|næ|nix|nul|intet|ingenting|ingen|ikke\b.*|ingen (?:materialer|ting)|"
    r"(?:jeg |det |der )?(?:har |er )?(?:jeg )?(?:ikke|ingenting|intet)\b.*)$"
)
_FYLD = re.compile(
    r"^(?:(?:nu|så|og|også|øh|altså|ja|derudover|desuden|samt|plus|jeg har|har jeg|der er|der har jeg|jeg|har|er|blev)\s+)*"
    r"(?:(?:brugt|brugte|taget|monteret|sat|skruet|kørt|hentet|afleveret|også|lige|der)\s+)*",
    re.IGNORECASE,
)
_BILLEDE = re.compile(r"\b(?:billede[rt]?|billederne|foto|fotos|fotoer)\b", re.IGNORECASE)
_UBESTEMT = {"nogle", "noget", "lidt", "enkelte", "diverse"}
# Sådan hører Siri nogle gange faste ord fra tømrerfaget.
_HOERT_FORKERT = [(re.compile(r"\b(?:ragplug|rawplug|ravplug|rawlplug|rågplug|rock ?plug)(s?)\b", re.IGNORECASE), r"rawlplug\1")]
_MAAL = {"mm", "cm", "millimeter", "centimeter"}


def _er_tal(o: str) -> bool:
    return tal(o) is not None


def _enhed(o: str) -> str | None:
    return _ENHEDER.get(o.lower().rstrip("."))


def _antal_foran(o: list[str]) -> tuple[float | None, int]:
    """Læs et antal forrest i ordene. Returnerer (antal, hvor mange ord det fyldte)."""
    if not o:
        return None, 0
    if o[0].lower() in ("en", "et") and len(o) > 1 and o[1].lower() in ("halv", "halvt"):
        return 0.5, 2
    if o[0].lower() in ("halv", "halvt"):
        return 0.5, 1
    if _er_tal(o[0]) and not (len(o) > 1 and o[1].lower() in _MAAL):
        n = tal(o[0])
        rest = [x.lower() for x in o[1:4]]
        for halv in (["og", "en", "halv"], ["og", "et", "halvt"], ["en", "halv"], ["et", "halvt"]):
            if rest[: len(halv)] == halv:
                return n + 0.5, 1 + len(halv)
        return n, 1
    return None, 0


def _del_op(o: list[str]) -> list[list[str]]:
    """Del ord som "en kasse skruer 4 rawlplugs en rulle pap" op i tre varer."""
    dele: list[list[str]] = []
    cur: list[str] = []
    har_vare = False
    i = 0
    while i < len(o):
        n, brugt = _antal_foran(o[i:])
        efter = o[i + brugt:] if brugt else []
        # Tal midt i teksten starter en ny vare, hvis der står en vare efter det.
        starter = har_vare and n is not None and efter and not (len(efter) == 1 and _enhed(efter[0]) and _er_tal(o[i]) and _uden_antal(cur))
        if starter:
            dele.append(cur)
            cur, har_vare = [], False
        if brugt and not har_vare:
            cur += o[i:i + brugt]
            i += brugt
            if i < len(o) and _enhed(o[i]) and i + 1 < len(o):
                cur.append(o[i])
                i += 1
            continue
        cur.append(o[i])
        har_vare = True
        i += 1
    if cur:
        dele.append(cur)
    return dele


def _uden_antal(o: list[str]) -> bool:
    return _antal_foran(o)[1] == 0


def _vare(o: list[str]) -> dict | None:
    antal, brugt = _antal_foran(o)
    rest = o[brugt:]
    if rest and rest[0].lower() in _UBESTEMT:
        rest = rest[1:]
    enhed = ""
    if antal is not None and len(rest) > 1 and (e := _enhed(rest[0])):
        enhed, rest = e, rest[1:]
        if rest and rest[0].lower() in ("af", "med"):
            rest = rest[1:]
    # "fodliste 3 meter" og "skruer 1 kasse": antallet står bagest.
    if antal is None and len(rest) >= 2:
        if _er_tal(rest[-1]):
            antal, rest = tal(rest[-1]), rest[:-1]
        elif len(rest) >= 3 and (e := _enhed(rest[-1])) and _er_tal(rest[-2]):
            antal, enhed, rest = tal(rest[-2]), e, rest[:-2]
    vare = " ".join(rest).strip(" .,")
    if not vare:
        return None
    if antal is not None and not enhed:
        enhed = "stk"
    return {"antal": antal, "enhed": enhed, "vare": vare[:200]}


def materialer(tekst: str) -> tuple[list[dict], bool]:
    """Returnerer (materialer, om der blev nævnt billeder)."""
    s = re.sub(r"\s+", " ", str(tekst or "")).strip()
    s = s.replace("½", " en halv")
    for fra, til in _HOERT_FORKERT:
        s = fra.sub(til, s)
    # "5 gange 80" og "5 x 80" er et mål, ikke et antal.
    for _ in range(2):
        s = re.sub(r"(\d+(?:[.,]\d+)?)\s*(?:x|×|\*|gange)\s*(\d+(?:[.,]\d+)?)", r"\1x\2", s, flags=re.IGNORECASE)
    s = re.sub(r"\b(stk|kl|ca)\.", r"\1", s, flags=re.IGNORECASE)
    ud: list[dict] = []
    billeder = False
    # Del ved komma, punktum og "og" – men ikke i "2,5" eller "to og en halv".
    for led in re.split(r"[,.](?!\d)|[;\n]|\s+(?:og|samt|plus)\s+(?!(?:en|et)\s+halvt?\b)", s):
        led = led.strip(" .,")
        if not led:
            continue
        if _BILLEDE.search(led):
            billeder = True
            continue
        if _INTET.match(led.lower()):
            continue
        if billeder and re.match(r"(?:jeg|som|der|de|dem)\b", led, re.IGNORECASE):
            continue  # "… billeder, jeg skal have lagt ind"
        led = _FYLD.sub("", led, count=1).strip()
        for del_ in _del_op(led.split()):
            if v := _vare(del_):
                ud.append(v)
    return ud[:60], billeder


_TALE = {"m": "meter", "m²": "kvadratmeter", "l": "liter", "kg": "kilo"}


def lavet(tekst: str) -> tuple[str, bool]:
    """Det udførte arbejde, som det blev sagt. Returnerer (tekst, om der blev nævnt billeder)."""
    s = re.sub(r"\s+", " ", str(tekst or "")).strip()
    if re.fullmatch(r"(?:nej|næ|ingenting|intet|ingen|ikke noget|det ved jeg ikke)", s.lower().strip(" .,!")):
        return "", False
    return s[:1].upper() + s[1:], bool(_BILLEDE.search(s))


def vare_tekst(m: dict) -> str:
    """{"antal": 2, "enhed": "kasse", "vare": "skruer"} -> "2 kasser skruer", som Siri kan læse op."""
    n, e, v = m.get("antal"), m.get("enhed") or "", m.get("vare") or ""
    e = _TALE.get(e, e)
    if n is None:
        return v
    if e == "stk":
        return f"{fmt(n)} {v}"
    if n >= 2:
        e = _FLERTAL.get(e, e)
    return f"{fmt(n)} {e} {v}".replace("  ", " ")


def opremsning(dele: list[str]) -> str:
    return dele[0] if len(dele) == 1 else ", ".join(dele[:-1]) + " og " + dele[-1] if dele else ""
