"""Yandex account: QR login to an x-token, web cookies from it, and the Quasar API.

The flows follow AlexxIT/YandexStation (MIT): `core/yandex_session.py` and `core/yandex_quasar.py`.
The x-token is stored locally (0600); web cookies are made from it on start and kept in memory.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx

PASSPORT = "https://passport.yandex.ru"
MOBILEPROXY = "https://mobileproxy.passport.yandex.net"
QUASAR = "https://iot.quasar.yandex.ru"
# Client of the Yandex mobile app that exchanges a web session for an x-token (as AlexxIT does).
X_CLIENT_ID = "c0ebe342af7d48fbbbfcf2d2eedb8f9e"
X_CLIENT_SECRET = "ad0a908f0aa341a182a37ecd75bc319e"
TIMEOUT = 20.0
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/131 Safari/537.36"


class YandexError(RuntimeError):
    """A login or API problem the user should see."""


def config_path() -> Path:
    env = os.environ.get("YANDEX_STATION_CONFIG")
    if env:
        return Path(env).expanduser()
    return Path.home() / ".config" / "yandex-station-mcp" / "account.json"


def load_account(path: Path | None = None) -> dict[str, Any] | None:
    path = path or config_path()
    return json.loads(path.read_text()) if path.exists() else None


def save_account(data: dict[str, Any], path: Path | None = None) -> None:
    path = path or config_path()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp, path)


# --- QR login (synchronous, for the CLI) ----------------------------------------------------


@dataclass
class QrLogin:
    link: str
    client: httpx.Client
    headers: dict[str, str]
    track: dict[str, Any]


def start_qr_login() -> QrLogin:
    c = httpx.Client(timeout=TIMEOUT, headers={"User-Agent": UA}, follow_redirects=True)
    r = c.get(f"{PASSPORT}/pwl-yandex")
    m = re.search(r'__CSRF__ = "([^"]+)', r.text)
    if r.status_code != 200 or not m:
        raise YandexError(f"QR login unavailable: HTTP {r.status_code}")
    headers = {"X-CSRF-Token": m[1]}
    r = c.post(
        f"{PASSPORT}/pwl-yandex/api/passport/auth/password/submit",
        json={"retpath": f"{PASSPORT}/"},
        headers=headers,
    )
    track = r.json()
    r = c.post(
        f"{PASSPORT}/pwl-yandex/api/passport/auth/magic/code",
        data={"location_id": "0", "magic_track_id": track["track_id"], "track_id": ""},
        headers=headers,
    )
    link = r.json().get("link")
    if not link:
        raise YandexError(f"no QR link: {r.text[:200]}")
    return QrLogin(link, c, headers, track)


def wait_qr_login(login: QrLogin, timeout: float = 600) -> dict[str, Any]:
    c = login.client
    deadline = time.time() + timeout
    while True:
        r = c.post(
            f"{PASSPORT}/pwl-yandex/api/passport/auth/magic/code/status",
            json=login.track,
            headers=login.headers,
        )
        resp = r.json()
        if resp.get("state") == "otp_auth_finished":
            break
        if time.time() > deadline:
            raise YandexError("QR login timed out")
        time.sleep(2)
    c.post(
        f"{PASSPORT}/pwl-yandex/api/passport/sessions/get_session",
        data={"track_id": resp["trackId"]},
        headers=login.headers,
    )
    cookie = "; ".join(f"{k}={v}" for k, v in c.cookies.items())
    r = c.post(
        f"{MOBILEPROXY}/1/bundle/oauth/token_by_sessionid",
        data={"client_id": X_CLIENT_ID, "client_secret": X_CLIENT_SECRET},
        headers={"Ya-Client-Host": "passport.yandex.ru", "Ya-Client-Cookie": cookie},
    )
    x_token = r.json().get("access_token")
    if not x_token:
        raise YandexError(f"no x-token: {r.text[:200]}")
    info = c.get(
        f"{MOBILEPROXY}/1/bundle/account/short_info/?avatar_size=islands-300",
        headers={"Authorization": f"OAuth {x_token}"},
    ).json()
    c.close()
    account = {"x_token": x_token, "uid": str(info.get("uid", "")), "login": info.get("login")}
    save_account(account)
    return account


# --- web session from the x-token -----------------------------------------------------------


class Session:
    """Cookies for yandex.ru made from the x-token, plus the CSRF token of the IoT web app."""

    def __init__(self, x_token: str, transport: httpx.AsyncBaseTransport | None = None):
        self.x_token = x_token
        self.client = httpx.AsyncClient(
            timeout=TIMEOUT, headers={"User-Agent": UA}, transport=transport
        )
        self.csrf: str | None = None
        self._ready = False
        self._lock = asyncio.Lock()
        self._last = 0.0

    async def _login(self) -> None:
        r = await self.client.post(
            f"{MOBILEPROXY}/1/bundle/auth/x_token/",
            data={"type": "x-token", "retpath": "https://www.yandex.ru"},
            headers={"Ya-Consumer-Authorization": f"OAuth {self.x_token}"},
        )
        resp = r.json()
        if resp.get("status") != "ok":
            raise YandexError(
                "the Yandex login has expired; log in again: `yandex-station-mcp login`"
            )
        r = await self.client.get(
            f"{resp['passport_host']}/auth/session/",
            params={"track_id": resp["track_id"]},
            follow_redirects=False,
        )
        if "/auth/finish" not in r.headers.get("location", ""):
            raise YandexError(f"cookie login failed: HTTP {r.status_code}")
        await self.client.get(r.headers["location"], follow_redirects=True)
        self.csrf = None
        self._ready = True

    async def _csrf(self) -> str:
        r = await self.client.get("https://yandex.ru/iot", follow_redirects=True)
        m = re.search(r'"csrfToken2":"(.+?)"', r.text)
        if not m:
            raise YandexError("no CSRF token on yandex.ru/iot")
        return m[1]

    async def request(self, method: str, url: str, **kw: Any) -> dict[str, Any]:
        async with self._lock:
            if not self._ready:
                await self._login()
            for attempt in range(3):
                delay = self._last + 0.2 - time.time()  # be gentle with Yandex
                if delay > 0:
                    await asyncio.sleep(delay)
                self._last = time.time()
                headers = {}
                if method != "GET":
                    if self.csrf is None:
                        self.csrf = await self._csrf()
                    headers["x-csrf-token"] = self.csrf
                r = await self.client.request(method, url, headers=headers, **kw)
                if r.status_code == 200:
                    data = r.json()
                    if data.get("status") not in (None, "ok"):
                        raise YandexError(f"{url}: {data}")
                    return data
                if r.status_code == 401 and attempt < 2:
                    await self._login()
                elif r.status_code == 403 and attempt < 2:
                    self.csrf = None
                else:
                    raise YandexError(f"{method} {url}: HTTP {r.status_code}")
            raise YandexError(f"{method} {url}: retries exhausted")


# --- speakers and their helper scenarios ----------------------------------------------------

MASK_EN = "0123456789abcdef-"
MASK_RU = "оеаинтсрвлкмдпуяы"
NOT_SPEAKERS = {"saturn", "mike", "cherry"}


def encode(uid: str) -> str:
    """Device id as Russian letters: the voice trigger of the speaker's helper scenario."""
    return "".join(MASK_RU[MASK_EN.index(s)] for s in uid)


def scenario(device_id: str, capability: dict[str, Any]) -> dict[str, Any]:
    return {
        "name": f"MCP {device_id[:8]}",
        "icon": "home",
        "triggers": [{"trigger": {"type": "scenario.trigger.voice", "value": encode(device_id)}}],
        "steps": [
            {
                "type": "scenarios.steps.actions.v2",
                "parameters": {
                    "items": [
                        {
                            "id": device_id,
                            "type": "step.action.item.device",
                            "value": {
                                "id": device_id,
                                "item_type": "device",
                                "capabilities": [capability],
                            },
                        }
                    ]
                },
            }
        ],
    }


def tts(text: str) -> dict[str, Any]:
    return {
        "type": "devices.capabilities.quasar",
        "state": {"instance": "tts", "value": {"text": text}},
    }


def text_action(text: str) -> dict[str, Any]:
    return {
        "type": "devices.capabilities.quasar.server_action",
        "state": {"instance": "text_action", "value": text},
    }


class Quasar:
    def __init__(self, session: Session):
        self.s = session
        self._locks: dict[str, asyncio.Lock] = {}

    async def speakers(self) -> list[dict[str, Any]]:
        data = await self.s.request("GET", f"{QUASAR}/m/v3/user/devices")
        out = []
        for house in data.get("households", []):
            rooms = {r["id"]: r["name"] for r in house.get("rooms", [])}
            for d in house.get("all", []):
                info = d.get("quasar_info")
                if not info or d.get("sharing_info") or info.get("platform") in NOT_SPEAKERS:
                    continue
                if not d.get("capabilities"):
                    continue  # modules and TVs have no cloud scenarios
                out.append(
                    {
                        "id": d["id"],
                        "name": d["name"],
                        "household": house.get("name"),
                        "room": rooms.get(d.get("room_id")) or d.get("room_name"),
                        "platform": info.get("platform"),
                        "online": d.get("state") == "online",
                    }
                )
        return out

    async def _scenario_id(self, device_id: str) -> str | None:
        data = await self.s.request("GET", f"{QUASAR}/m/user/scenarios")
        trigger = encode(device_id)
        for sc in data.get("scenarios", []):
            for t in sc.get("triggers") or []:
                if t.get("value") == trigger:
                    return sc["id"]
        return None

    async def run(self, device_id: str, capability: dict[str, Any]) -> None:
        """Point the speaker's helper scenario at this action and run it.

        One action at a time per speaker: they share the scenario.
        """
        payload = scenario(device_id, capability)
        async with self._locks.setdefault(device_id, asyncio.Lock()):
            sid = await self._scenario_id(device_id)
            if sid is None:
                res = await self.s.request("POST", f"{QUASAR}/m/v4/user/scenarios", json=payload)
                sid = res["scenario_id"]
            else:
                await self.s.request("PUT", f"{QUASAR}/m/v4/user/scenarios/{sid}", json=payload)
            await self.s.request("POST", f"{QUASAR}/m/user/scenarios/{sid}/actions")
