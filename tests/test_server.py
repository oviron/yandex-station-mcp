import asyncio
import json
import stat
import subprocess
import sys
from importlib.metadata import version

import httpx
import pytest

from yandex_station_mcp import server, session

DEVICES = {
    "status": "ok",
    "households": [
        {
            "name": "Мой дом",
            "rooms": [{"id": "r1", "name": "Спальня"}],
            "all": [
                {
                    "id": "aaaa-1",
                    "name": "Мини",
                    "room_id": "r1",
                    "state": "online",
                    "quasar_info": {"platform": "yandexmini_2"},
                    "capabilities": [{}],
                },
                {"id": "bbbb-2", "name": "Лампа", "state": "online", "capabilities": [{}]},
                {
                    "id": "cccc-3",
                    "name": "Модуль",
                    "state": "online",
                    "quasar_info": {"platform": "yandexmodule"},
                    "capabilities": [],
                },
            ],
        }
    ],
}


class FakeSession:
    def __init__(self, scenarios):
        self.scenarios, self.calls = scenarios, []

    async def request(self, method, url, **kw):
        self.calls.append((method, url.split("yandex.ru")[1], kw.get("json")))
        if url.endswith("/m/v3/user/devices"):
            return DEVICES
        if url.endswith("/m/user/scenarios") and method == "GET":
            return {"status": "ok", "scenarios": self.scenarios}
        if method == "POST" and url.endswith("/m/v4/user/scenarios"):
            return {"status": "ok", "scenario_id": "new"}
        return {"status": "ok"}


@pytest.fixture
def fake(monkeypatch):
    def make(scenarios):
        fs = FakeSession(scenarios)
        monkeypatch.setattr(server, "_quasar", session.Quasar(fs))
        return fs

    return make


def test_encode_is_letters_only():
    assert session.encode("0123456789abcdef-") == session.MASK_RU


async def test_only_cloud_speakers_listed(fake):
    fake([])
    sp = await server.list_speakers()
    assert [s["name"] for s in sp] == ["Мини"] and sp[0]["room"] == "Спальня"


async def test_say_creates_scenario_then_runs(fake):
    fs = fake([])
    await server.say("Спальня", "привет")
    methods = [(m, u) for m, u, _ in fs.calls]
    assert ("POST", "/m/v4/user/scenarios") in methods
    assert ("POST", "/m/user/scenarios/new/actions") in methods
    body = next(j for m, u, j in fs.calls if u == "/m/v4/user/scenarios")
    cap = body["steps"][0]["parameters"]["items"][0]["value"]["capabilities"][0]
    assert cap["state"] == {"instance": "tts", "value": {"text": "привет"}}


async def test_volume_reuses_existing_scenario(fake):
    trig = session.encode("aaaa-1")
    fs = fake([{"id": "s9", "triggers": [{"type": "scenario.trigger.voice", "value": trig}]}])
    await server.set_volume("мини", 4)
    put = next(j for m, u, j in fs.calls if m == "PUT")
    cap = put["steps"][0]["parameters"]["items"][0]["value"]["capabilities"][0]
    assert cap["state"]["value"] == "громкость 4"
    assert ("POST", "/m/user/scenarios/s9/actions", None) in fs.calls


async def test_unknown_speaker(fake):
    fake([])
    with pytest.raises(server.StationError, match="speakers"):
        await server.command("Кухня", "стоп")


def test_server_reports_its_version():
    init = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2025-06-18",
            "capabilities": {},
            "clientInfo": {"name": "test", "version": "0"},
        },
    }
    with subprocess.Popen(
        [sys.executable, "-m", "yandex_station_mcp.cli"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    ) as proc:
        proc.stdin.write(json.dumps(init) + "\n")
        proc.stdin.flush()
        info = json.loads(proc.stdout.readline())["result"]["serverInfo"]
        proc.stdin.close()
    assert info["version"] == version("yandex-station-mcp")


def test_only_a_new_folder_is_made_private(tmp_path):
    shared = tmp_path / "shared"
    shared.mkdir()
    shared.chmod(0o755)
    for folder, mode in ((shared, 0o755), (tmp_path / "new", 0o700)):
        path = folder / "account.json"
        session.save_account({}, path)
        assert stat.S_IMODE(folder.stat().st_mode) == mode
        assert stat.S_IMODE(path.stat().st_mode) == 0o600


async def test_actions_on_one_speaker_do_not_mix(fake):
    scenarios = []
    fs = fake(scenarios)
    plain = fs.request

    async def slow(method, url, **kw):
        res = await plain(method, url, **kw)
        if res.get("scenario_id"):
            trigger = {"type": "scenario.trigger.voice", "value": session.encode("aaaa-1")}
            scenarios.append({"id": "new", "triggers": [trigger]})
        await asyncio.sleep(0)
        return res

    fs.request = slow
    await asyncio.gather(server.say("мини", "один"), server.say("мини", "два"))
    started, step = [], None
    for method, url, body in fs.calls:
        if body:
            item = body["steps"][0]["parameters"]["items"][0]
            step = item["value"]["capabilities"][0]["state"]["value"]["text"]
        elif method == "POST" and url.endswith("/actions"):
            started.append(step)
    assert sorted(started) == ["два", "один"]
    assert len(scenarios) == 1


async def _error_text(tool, args):
    """What the client gets when a tool fails."""
    try:
        result = await server.mcp.call_tool(tool, args)
    except server.ToolError as exc:  # mcp 1.x raises
        return str(exc)
    assert result.is_error  # mcp 2.x returns an error result
    return result.content[0].text


@pytest.mark.parametrize("tool", ["list_speakers", "say"])
@pytest.mark.parametrize(
    ("answer", "reason"),
    [
        (
            httpx.ConnectError("no route to host"),
            "request to Yandex failed: ConnectError",
        ),
        (httpx.ReadTimeout(""), "request to Yandex failed: ReadTimeout"),
        (
            httpx.LocalProtocolError("Illegal header value b'OAuth SECRET'"),
            "request to Yandex failed: LocalProtocolError",
        ),
        (httpx.Response(200, text="<html>"), "JSONDecodeError"),
        (httpx.Response(200, json={"status": "error"}), "the Yandex login has expired"),
    ],
)
async def test_cloud_failure_reaches_the_client(monkeypatch, tool, answer, reason):
    def handle(request):
        if isinstance(answer, Exception):
            raise answer
        return answer

    web = session.Session("SECRET", transport=httpx.MockTransport(handle))
    monkeypatch.setattr(server, "_quasar", session.Quasar(web))
    args = {"speaker": "мини", "text": "привет"} if tool == "say" else {}
    text = await _error_text(tool, args)
    assert reason in text and "SECRET" not in text
