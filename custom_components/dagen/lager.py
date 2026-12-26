"""Lager for Dagen: én fil pr. Home Assistant-bruger, billeder ved siden af."""

from __future__ import annotations

import json
import logging
import os
import re
import secrets
import threading
from pathlib import Path

from .const import MAX_RECORD_BYTES

_LOGGER = logging.getLogger(__name__)
_ID_RE = re.compile(r"^[A-Za-z0-9_-][A-Za-z0-9_.:-]{2,119}$")
_USER_RE = re.compile(r"^[A-Za-z0-9]{8,64}$")


class Lager:
    """Dagens steder:  /config/dagen/<bruger-id>.json – {id: {..., "updated": ms}}, nyeste udgave vinder.

    Billeder:       /config/dagen/billeder/<bruger-id>/<billed-id>.jpg
    Siri-nøgler:    /config/dagen/siri-noegler.json – {nøgle: bruger-id}
    """

    def __init__(self, root: str) -> None:
        self.root = Path(root)
        self._laas = threading.Lock()

    def ensure(self) -> None:
        (self.root / "billeder").mkdir(parents=True, exist_ok=True)

    # --- filer ---
    def _fil(self, uid: str) -> Path:
        if not _USER_RE.match(uid):
            raise ValueError("ugyldig bruger")
        return self.root / f"{uid}.json"

    @staticmethod
    def _laes(f: Path) -> dict:
        """En ødelagt fil giver fejl i stedet for en tom dag, så den ikke bliver overskrevet."""
        if not f.exists():
            return {}
        d = json.loads(f.read_text(encoding="utf-8"))
        if not isinstance(d, dict):
            raise ValueError(f"{f.name} har forkert indhold")
        return d

    @staticmethod
    def _skriv(f: Path, d: dict) -> None:
        tmp = f.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, f)

    # --- steder ---
    def sync(self, uid: str, indkomne: list) -> dict[str, dict]:
        """Flet poster ind og returnér alle brugerens poster."""
        with self._laas:
            f = self._fil(uid)
            data = self._laes(f)
            aendret = False
            for r in indkomne:
                if not isinstance(r, dict):
                    continue
                rid, upd = r.get("id"), r.get("updated")
                if not isinstance(rid, str) or not _ID_RE.match(rid):
                    continue
                if isinstance(upd, bool) or not isinstance(upd, (int, float)):
                    continue
                if len(json.dumps(r, ensure_ascii=False).encode()) > MAX_RECORD_BYTES:
                    continue
                cur = data.get(rid)
                if cur is None or upd > cur.get("updated", 0):
                    data[rid] = r
                    aendret = True
            if aendret:
                self._skriv(f, data)
            return data

    # --- billeder ---
    def _billedfil(self, uid: str, bid: str) -> Path:
        self._fil(uid)
        if not _ID_RE.match(bid):
            raise ValueError("ugyldigt billede")
        return self.root / "billeder" / uid / f"{bid}.jpg"

    def gem_billede(self, uid: str, bid: str, data: bytes) -> None:
        f = self._billedfil(uid, bid)
        f.parent.mkdir(parents=True, exist_ok=True)
        tmp = f.with_suffix(".tmp")
        tmp.write_bytes(data)
        os.replace(tmp, f)

    def hent_billede(self, uid: str, bid: str) -> bytes | None:
        f = self._billedfil(uid, bid)
        return f.read_bytes() if f.exists() else None

    def slet_billede(self, uid: str, bid: str) -> None:
        self._billedfil(uid, bid).unlink(missing_ok=True)

    # --- Siri-nøgler: et hemmeligt link pr. bruger, som kun kan lægge steder ind ---
    def noegle(self, uid: str, ny: bool = False) -> str:
        self._fil(uid)
        with self._laas:
            f = self.root / "siri-noegler.json"
            d = self._laes(f)
            gamle = [k for k, v in d.items() if v == uid]
            if gamle and not ny:
                return gamle[0]
            for k in gamle:
                del d[k]
            k = secrets.token_urlsafe(24)
            d[k] = uid
            self._skriv(f, d)
            return k

    def bruger(self, noegle: str) -> str | None:
        for k, v in self._laes(self.root / "siri-noegler.json").items():
            if secrets.compare_digest(k.encode(), noegle.encode()):
                return v
        return None
