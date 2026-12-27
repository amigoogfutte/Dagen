"""Dagen: hvor har jeg været, hvor længe, hvad har jeg lavet, og hvad har jeg brugt.

Genvejen "Dagen" på iPhonen stiller fire spørgsmål (også i CarPlay) og sender svarene hertil.
Appen viser dagen og bruges til at rette og til at lægge billeder ind.
"""

from __future__ import annotations

import json
import logging
import secrets
import time
from pathlib import Path

from aiohttp import web

from homeassistant.components import frontend
from homeassistant.components.http import HomeAssistantView, StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.network import NoURLAvailableError, get_url
from homeassistant.util import dt as dt_util

from . import sager, tolk
from .const import (
    APP_URL,
    DOMAIN,
    MAX_BODY_BYTES,
    MAX_IMAGE_BYTES,
    MAX_SIRI_BYTES,
    PANEL_URL_PATH,
    STORAGE_DIR,
    TIMER_DIR,
)
from .lager import Lager

_LOGGER = logging.getLogger(__name__)
WWW = Path(__file__).parent / "www"

# Navnene på felterne i genvejen. iPhonen skriver gerne stort begyndelsesbogstav, og det er i orden.
_FELTER = {
    "sted": ("sted", "hvor", "adresse"),
    "tid": ("tid", "timer", "hvor længe"),
    "lavet": ("lavet", "arbejde", "udført", "beskrivelse"),
    "materialer": ("materialer", "materiale", "brugt"),
}


class _View(HomeAssistantView):
    requires_auth = True

    def __init__(self, hass: HomeAssistant, lager: Lager) -> None:
        self.hass, self.lager = hass, lager

    async def _koer(self, fn, *args):
        return await self.hass.async_add_executor_job(fn, *args)


class SyncView(_View):
    """POST {"poster": [...]}: flet ind og få alle brugerens poster tilbage."""

    url = "/api/dagen/sync"
    name = "api:dagen:sync"

    async def post(self, request: web.Request) -> web.Response:
        body = await request.read()
        if len(body) > MAX_BODY_BYTES:
            return self.json_message("For stor", 413)
        try:
            obj = json.loads(body)
        except ValueError:
            return self.json_message("Ugyldig JSON", 400)
        poster = obj.get("poster") if isinstance(obj, dict) else None
        if not isinstance(poster, list):
            return self.json_message("Forkert indhold", 400)
        try:
            data = await self._koer(self.lager.sync, request["hass_user"].id, poster)
        except (OSError, ValueError):
            _LOGGER.exception("Kunne ikke gemme")
            return self.json_message("Kunne ikke gemme", 500)
        return self.json({"poster": list(data.values())})


class BilledeView(_View):
    """Billeder (JPEG). GET henter, PUT gemmer, DELETE sletter."""

    url = "/api/dagen/billede/{bid}"
    name = "api:dagen:billede"

    async def get(self, request: web.Request, bid: str) -> web.Response:
        try:
            data = await self._koer(self.lager.hent_billede, request["hass_user"].id, bid)
        except ValueError:
            return self.json_message("Ugyldigt", 400)
        if data is None:
            return self.json_message("Findes ikke", 404)
        return web.Response(body=data, content_type="image/jpeg", headers={"Cache-Control": "private, max-age=31536000"})

    async def put(self, request: web.Request, bid: str) -> web.Response:
        body = await request.read()
        if len(body) > MAX_IMAGE_BYTES:
            return self.json_message("Billedet er for stort", 413)
        if not body.startswith(b"\xff\xd8"):
            return self.json_message("Kun JPEG", 400)
        try:
            await self._koer(self.lager.gem_billede, request["hass_user"].id, bid, body)
        except ValueError:
            return self.json_message("Ugyldigt", 400)
        return self.json({"ok": True})

    async def delete(self, request: web.Request, bid: str) -> web.Response:
        try:
            await self._koer(self.lager.slet_billede, request["hass_user"].id, bid)
        except ValueError:
            return self.json_message("Ugyldigt", 400)
        return self.json({"ok": True})


class SiriLinkView(_View):
    """Linket til genvejen. GET: hent (laves første gang). POST: lav et nyt, så det gamle holder op med at virke."""

    url = "/api/dagen/sirilink"
    name = "api:dagen:sirilink"

    async def _svar(self, request: web.Request, ny: bool) -> web.Response:
        k = await self._koer(self.lager.noegle, request["hass_user"].id, ny)
        try:
            udefra = get_url(self.hass, allow_internal=False, allow_ip=False, prefer_cloud=True)
        except NoURLAvailableError:
            udefra = None
        return self.json({"sti": f"/api/dagen/siri/{k}", "udefra": udefra})

    async def get(self, request: web.Request) -> web.Response:
        return await self._svar(request, False)

    async def post(self, request: web.Request) -> web.Response:
        return await self._svar(request, True)


def _felter(obj: dict) -> dict[str, str]:
    d = {str(k).strip().lower(): str(v).strip() for k, v in obj.items() if v is not None}
    return {f: next((d[n] for n in navne if d.get(n)), "")[:2000] for f, navne in _FELTER.items()}


def ny_post(sagt: dict[str, str], nu, alle_sager: list[dict]) -> tuple[dict, str]:
    """Lav en post ud fra svarene, og den sætning Siri skal sige bagefter."""
    ms = int(time.time() * 1000)
    timer = tolk.tid(sagt["tid"], hel_dag=6 if nu.weekday() == 4 else 7.75)
    varer, billeder = tolk.materialer(sagt["materialer"])
    lavet, billeder2 = tolk.lavet(sagt["lavet"])
    billeder = billeder or billeder2
    sted = tolk.sted(sagt["sted"])
    sag, antal_sager = sager.find(sted, alle_sager)
    nummer = sager.nummer(sted)
    if sag:
        sted = sag["adresse"] or (sag["tekst"] or f"Sag {sag['nr']}" if nummer else sted)
    post = {
        "id": f"s-siri-{ms:x}-{secrets.token_hex(3)}",
        "kind": "sted",
        "dato": nu.strftime("%Y-%m-%d"),
        "kl": nu.strftime("%H:%M"),
        "sted": sted,
        "sag": {"id": sag["id"], "nr": sag["nr"], "bf": sag["bf"], "auto": True} if sag else None,
        "timer": timer,
        "materialer": varer,
        "lavet": lavet,
        "billeder": [],
        "manglerBilleder": billeder,
        "sagt": sagt,
        "kilde": "siri",
        "oprettet": ms,
        "updated": ms,
    }
    # Postnummer og by siges ikke højt, når adressen kommer fra sagen.
    kort = sted.split(",")[0] if sag else sted
    dele = [x for x in (kort, f"sag {sag['nr']}" if sag else "", tolk.tid_tekst(timer)) if x]
    svar = ["Gemt. " + ", ".join(dele) + "." if dele else "Gemt."]
    if nummer and not antal_sager:
        svar.append("Det sagsnummer findes ikke i JCF Timer.")
    if antal_sager > 1:
        svar.append(f"Der er {antal_sager} åbne sager, der passer, så vælg sagen i appen.")
    if lavet:
        # En lang forklaring skal ikke læses op igen i bilen.
        svar.append(lavet.rstrip(" .") + "." if len(lavet) <= 120 else "Arbejdet er skrevet ned.")
    if varer:
        svar.append(tolk.opremsning([tolk.vare_tekst(m) for m in varer]) + ".")
    if not sted:
        svar.append("Jeg fik ikke stedet med, så skriv det i appen.")
    if timer is None:
        svar.append("Jeg forstod ikke tiden, så ret den i appen.")
    if billeder:
        svar.append("Husk at lægge billederne ind.")
    return post, " ".join(svar)


class SiriView(_View):
    """Genvejen "Dagen" sender {"sted", "tid", "lavet", "materialer"} hertil, alle som tekst.

    Svaret er ren tekst, som genvejen læser højt. Adgangen er nøglen i linket: den kan kun lægge
    steder ind på én brugers dag og ikke læse noget.
    """

    url = "/api/dagen/siri/{noegle}"
    name = "api:dagen:siri"
    requires_auth = False

    async def get(self, request: web.Request, noegle: str) -> web.Response:
        if not await self._koer(self.lager.bruger, noegle):
            return web.Response(status=403, text="Linket til Dagen virker ikke længere. Hent et nyt i appen.")
        return web.Response(text="Linket virker, men genvejen skal stå på metoden POST.")

    async def post(self, request: web.Request, noegle: str) -> web.Response:
        uid = await self._koer(self.lager.bruger, noegle)
        if not uid:
            return web.Response(status=403, text="Linket til Dagen virker ikke længere. Hent et nyt i appen.")
        bruger = await self.hass.auth.async_get_user(uid)
        if bruger is None or not bruger.is_active:
            return web.Response(status=403, text="Linket til Dagen virker ikke længere. Hent et nyt i appen.")
        body = await request.read()
        if len(body) > MAX_SIRI_BYTES:
            return web.Response(status=413, text="Det var for meget på én gang. Prøv igen.")
        try:
            obj = json.loads(body or b"{}")
        except ValueError:
            obj = None
        if not isinstance(obj, dict):
            return web.Response(status=400, text="Genvejen er sat forkert op. Brødteksten skal være JSON.")
        sagt = _felter(obj)
        if not any(sagt.values()):
            return web.Response(status=400, text="Jeg fik ingen svar med. Se felterne i genvejen efter.")
        alle_sager = await self._koer(sager.laes, Path(self.hass.config.path(TIMER_DIR, f"{uid}.json")))
        post, svar = ny_post(sagt, dt_util.now(), alle_sager)
        try:
            await self._koer(self.lager.sync, uid, [post])
        except (OSError, ValueError):
            _LOGGER.exception("Kunne ikke gemme fra Siri")
            return web.Response(status=500, text="Det blev ikke gemt. Prøv igen senere.")
        return web.Response(text=svar)


class AppRedirectView(HomeAssistantView):
    """Kort adresse: /dagen-start → appen."""

    url = "/dagen-start"
    name = "dagen:start"
    requires_auth = False

    async def get(self, request: web.Request) -> web.Response:
        raise web.HTTPFound(f"{APP_URL}/index.html")


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Sæt integrationen op."""
    lager = Lager(hass.config.path(STORAGE_DIR))
    await hass.async_add_executor_job(lager.ensure)

    data = hass.data.setdefault(DOMAIN, {})
    if not data.get("http_registered"):
        # HTTP-ruter kan ikke fjernes igen, så de registreres kun én gang pr. opstart.
        await hass.http.async_register_static_paths([StaticPathConfig(APP_URL, str(WWW), False)])
        for view in (SyncView, BilledeView, SiriLinkView, SiriView):
            hass.http.register_view(view(hass, lager))
        hass.http.register_view(AppRedirectView())
        data["http_registered"] = True

    frontend.async_register_built_in_panel(
        hass,
        component_name="iframe",
        sidebar_title="Dagen",
        sidebar_icon="mdi:map-marker-path",
        frontend_url_path=PANEL_URL_PATH,
        config={"url": f"{APP_URL}/index.html"},
        require_admin=False,
        update=True,
    )
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Fjern sidepanelet."""
    frontend.async_remove_panel(hass, PANEL_URL_PATH)
    return True
