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
