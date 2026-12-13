# yandex-station-mcp

MCP server for Yandex Stations (Alice speakers) through the Yandex cloud, so it works from anywhere:
make a speaker say text, send Alice a command as if spoken, set the volume.

The official Smart Home API cannot do this; the server uses the Quasar API of the
`yandex.ru/iot` web app, the way [AlexxIT/YandexStation](https://github.com/AlexxIT/YandexStation)
(MIT) does. Each speaker gets one helper scenario named `MCP <id>` with a hidden voice trigger:
the server points it at the action and runs it.

## Login

`yandex-station-mcp login` prints a QR code and a link; scan or open it and confirm in the Yandex app.
The resulting x-token gives access to the whole Yandex account: it is stored only in
`~/.config/yandex-station-mcp/account.json` (0600); web cookies are made from it at start and kept
in memory.

## Tools

| Tool | What it does |
|---|---|
| `list_speakers` | speakers with id, name, home, room, platform, online |
| `say` | speak text aloud |
| `command` | text command to Alice («включи радио», «стоп», «громче») |
| `set_volume` | volume 0-10 |

## Install and develop

```bash
uv tool install --force .
uv run --with pytest --with pytest-asyncio pytest
uv run --with ruff ruff check .
```

## License

MIT
