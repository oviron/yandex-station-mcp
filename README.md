<div align="center">

<a href="https://github.com/oviron/yandex-station-mcp"><img src="https://raw.githubusercontent.com/oviron/oviron/main/brand/banner-yandex-station-mcp.jpg" alt="Yandex Station MCP: let an AI agent speak through your Alice speakers" width="100%"></a>

**English** · [Русский](README.ru.md)

<p>
<a href="https://github.com/oviron/yandex-station-mcp/releases/latest"><img src="https://img.shields.io/github/v/release/oviron/yandex-station-mcp?style=flat-square&labelColor=162B3D&color=A78BFA" alt="Latest release"></a>
<a href="https://github.com/oviron/yandex-station-mcp/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/oviron/yandex-station-mcp/ci.yml?branch=main&label=CI&style=flat-square&labelColor=162B3D" alt="CI"></a>
<img src="https://img.shields.io/badge/python-3.11--3.14-2B6CB0?style=flat-square&labelColor=162B3D" alt="Python 3.11-3.14">
<a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-2B6CB0?style=flat-square&labelColor=162B3D" alt="MIT license"></a>
</p>

</div>

# yandex-station-mcp

An MCP server that lets an AI agent use your Yandex Stations (Alice speakers): make a speaker say text, send Alice a
command as if it were spoken, set the volume. It goes through the Yandex cloud, so it works from anywhere, not only from
the home network.

The official Yandex Smart Home API cannot do this. The server uses the API behind the `yandex.ru/iot` web app, the way
[AlexxIT/YandexStation](https://github.com/AlexxIT/YandexStation) does for Home Assistant. You sign in with a QR code;
the server never sees your password.

**Status:** beta. Python 3.11-3.14, MCP SDK 1.x and 2.x; tested in CI on Linux and macOS, not tested on Windows.
Unofficial: not affiliated with Yandex, and the API it uses is undocumented and can change.

## Example

> Tell the kitchen that dinner is ready, then set that speaker to 3.

The agent calls (example, the names are made up):

```text
say(speaker="Kitchen", text="Dinner is ready")
  -> {"speaker": "Station Mini", "household": "Home", "done": "said"}
set_volume(speaker="Kitchen", level=3)
  -> {"speaker": "Station Mini", "household": "Home", "done": "volume 3"}
```

## What it reads and what it changes

- **Reads:** the speakers of your account with their id, name, home, room, model and online state.
- **Changes:** what a speaker says and does, and its volume. People in the room hear it.
- **Leaves in your account:** one helper scenario per speaker, named `MCP <first 8 characters of its id>`. It appears on
  the first action and is reused after that.
- **`command` is a broad permission:** it can do whatever Alice does by voice on that speaker, other smart home devices
  included.

What the tools return goes to the AI model your client uses. Tools that change something are marked as such for the
client, so it can ask you before each call.

## Install

You need [uv](https://docs.astral.sh/uv/getting-started/installation/) and Git. uv downloads a suitable Python if there
is none.

```bash
uv tool install git+https://github.com/oviron/yandex-station-mcp
```

If the shell does not find the command afterwards, run `uv tool update-shell` and open a new terminal.

To stay on one release, add its tag: `@v0.1.2` at the end of the address.
[Releases](https://github.com/oviron/yandex-station-mcp/releases) also have the wheel, `SHA256SUMS` and a build
attestation, which you can check with the GitHub CLI:

```bash
gh release download v0.1.2 --repo oviron/yandex-station-mcp --pattern '*.whl'
gh attestation verify yandex_station_mcp-0.1.2-py3-none-any.whl --repo oviron/yandex-station-mcp
```

## Sign in

```bash
yandex-station-mcp login
yandex-station-mcp status
```

`login` prints a QR code and a link. Scan the code with the phone camera or the Yandex app, or open the link, and
confirm. `--png qr.png` saves the code as an image instead, `--timeout` sets how long to wait in seconds (600 by
default). `status` shows which account is stored.

The login is stored in `~/.config/yandex-station-mcp/account.json`, see [Security](#security-and-revoking-access).

## Connect a client

The server talks to the client over stdio; the client starts it by itself.

**Claude Code**

```bash
claude mcp add --scope user yandex-station -- yandex-station-mcp
```

**Codex**

```bash
codex mcp add yandex-station -- yandex-station-mcp
```

or in `~/.codex/config.toml`:

```toml
[mcp_servers.yandex-station]
command = "yandex-station-mcp"
```

**Claude Desktop**

Open **Settings > Developer > Edit Config**, add the server to `claude_desktop_config.json`, then quit and reopen the
app. Desktop apps often do not see the `PATH` of your terminal, so put the full path here; `which yandex-station-mcp`
prints it.

```json
{
  "mcpServers": {
    "yandex-station": {
      "command": "/full/path/to/yandex-station-mcp"
    }
  }
}
```

**Cursor**

In `~/.cursor/mcp.json`, or `.cursor/mcp.json` for one project:

```json
{
  "mcpServers": {
    "yandex-station": {
      "type": "stdio",
      "command": "/full/path/to/yandex-station-mcp"
    }
  }
}
```

## Tools

| Tool            | Access     | What it does                                                                           |
| --------------- | ---------- | -------------------------------------------------------------------------------------- |
| `list_speakers` | read       | Speakers with id, name, home, room, platform and online state                          |
| `say`           | **change** | Speak text aloud, up to 1000 characters                                                |
| `command`       | **change** | Send Alice a text command, such as `включи радио` (turn on the radio) or `стоп` (stop) |
| `set_volume`    | **change** | Set the volume, 0 to 10                                                                |

`speaker` is an id, a name, a room, or a part of a name that fits only one speaker.

## Configuration

Nothing is required. Environment variables:

| Variable                | Default                                     | Purpose                   |
| ----------------------- | ------------------------------------------- | ------------------------- |
| `YANDEX_STATION_CONFIG` | `~/.config/yandex-station-mcp/account.json` | Where the login is stored |

For a second account, log in with `YANDEX_STATION_CONFIG` set to another file and add the server to the client once more
under another name with the same variable:

```bash
YANDEX_STATION_CONFIG=~/.config/yandex-station-mcp/second.json yandex-station-mcp login
claude mcp add --scope user yandex-station-2 -e YANDEX_STATION_CONFIG="$HOME/.config/yandex-station-mcp/second.json" -- yandex-station-mcp
```

## How it works

1. `login` exchanges the confirmed QR code for an x-token, the kind of token Yandex mobile apps use, and stores it.
2. On first use the server makes web cookies from the x-token and keeps them in memory only.
3. For each speaker it keeps one scenario with a hidden voice trigger. An action rewrites the only step of that scenario
   (say text or run a text command) and starts it.
4. `set_volume` is the text command `громкость N` (volume N).

It connects to `passport.yandex.ru`, `mobileproxy.passport.yandex.net`, `iot.quasar.yandex.ru` and `yandex.ru`.

## Limits

- Alice's answer does not come back: a tool reports that the action was started, not what Alice replied.
- Speakers that someone shared with you are not listed, nor are devices without cloud scenarios, such as modules and
  TVs.
- Commands are in Russian, as you would say them to Alice.
- Actions for one speaker share its scenario, so the server runs them one at a time. Two clients that each start their
  own server do not wait for each other, and one action can replace the other.

## Security and revoking access

The x-token opens your **whole Yandex account**, not only the speakers. It is kept in plain text in
`~/.config/yandex-station-mcp/account.json`, readable only by your user (mode `0600`). Do not share or commit this file.
If the folder does not exist, the server creates it with mode `0700`; it does not change the permissions of an existing
folder.

To cut off access, open [Yandex ID, Security](https://id.yandex.ru/security), then **Devices**, and choose **Sign out
everywhere**. It signs you out on your own devices too. Whether this login is shown there as a separate device has not
been checked.

To report a vulnerability, see the [security policy](https://github.com/oviron/.github/blob/main/SECURITY.md).

## Update and uninstall

```bash
uv tool upgrade yandex-station-mcp
```

Restart the client afterwards. What changed is in the [changelog](CHANGELOG.md).

To remove everything, including the stored login:

```bash
claude mcp remove --scope user yandex-station   # or: codex mcp remove yandex-station
uv tool uninstall yandex-station-mcp
rm -r ~/.config/yandex-station-mcp
```

Then delete the `MCP ...` scenarios in the Yandex smart home app.

Uninstalling does not end the login on the server side; see [above](#security-and-revoking-access) for that.

## Troubleshooting

| Message                               | What to do                                                                                                                            |
| ------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------- |
| `not logged in`                       | Run `yandex-station-mcp login`.                                                                                                       |
| `the Yandex login has expired`        | The x-token no longer works. Run `yandex-station-mcp login`, then restart the MCP server or the client.                               |
| `speaker ... is ambiguous or unknown` | The message lists the speakers it knows. Use the id if two have the same name.                                                        |
| `... is offline`                      | Yandex reports the speaker as disconnected. Check its power and Wi-Fi.                                                                |
| `QR login timed out`                  | Run `login` again, with a larger `--timeout` if you need more time.                                                                   |
| `request to Yandex failed: ...`       | No connection to Yandex, or no answer in time. Check the network. The speaker may still have done it: ask before repeating a command. |

If the client cannot start the server at all, use the full path to the command, as in the Claude Desktop example.

## Development

```bash
git clone https://github.com/oviron/yandex-station-mcp
cd yandex-station-mcp
uv run pytest                            # offline, no account needed
uv run --with 'mcp<2' python -m pytest   # the same with MCP SDK 1.x
uv run ruff check . && uv run ruff format --check .
uv build
```

A `v*` tag builds the package and publishes the GitHub release.
[Contributing guide](https://github.com/oviron/.github/blob/main/CONTRIBUTING.md).

## Related projects

- [xiaomi-cloud-mcp](https://github.com/oviron/xiaomi-cloud-mcp): Xiaomi Mi Home devices, such as Yeelight and Mijia.
- [tuya-sharing-mcp](https://github.com/oviron/tuya-sharing-mcp): Tuya devices from Smart Life and Tuya Smart.
- [yandex-iot-mcp](https://github.com/oviron/yandex-iot-mcp): Yandex Smart Home devices, groups and scenarios through
  the official API.
- [dreame-cli](https://github.com/oviron/dreame-cli): CLI and MCP server for Dreame robot vacuums.

## License and credits

[MIT](LICENSE). The login and scenario flows follow [AlexxIT/YandexStation](https://github.com/AlexxIT/YandexStation)
(MIT).
