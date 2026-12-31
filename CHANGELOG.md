# Changelog

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the versions follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.1.2] - 2026-12-31

### Fixed

- A failed tool call tells the agent the reason: a network failure or an answer that is not JSON. With MCP SDK 2.x the agent saw only `Error executing tool`. Failures are named by their type only, because their text can hold a token.

## [0.1.1] - 2026-12-31

### Added

- The server reports its version to the client.

### Fixed

- Two actions sent to one speaker at the same moment no longer replace each other: the server runs them one at a time.
- Saving the login no longer changes the permissions of an existing folder, for example one set in `YANDEX_STATION_CONFIG`. A folder the server creates still gets mode `0700`.
- The lower bound of the MCP SDK is 1.21.1. Older versions were allowed but do not start with current Pydantic.
- README: corrected the advice for an expired login and other details.

## [0.1.0] - 2026-12-31

First release.

### Added

- `list_speakers`: the Yandex Stations of the account with home, room, platform and online state.
- `say`, `command` and `set_volume`: speak text, send Alice a text command, set the volume from 0 to 10. They work through the Yandex cloud with one helper scenario per speaker.
- `login` by QR code or link, with `--png` and `--timeout`; `status` shows the stored account.
- Tool annotations that separate reading from actions people can hear.
- Support for MCP SDK 1.x and 2.x on Python 3.11 to 3.14.

[Unreleased]: https://github.com/oviron/yandex-station-mcp/compare/v0.1.2...HEAD
[0.1.2]: https://github.com/oviron/yandex-station-mcp/compare/v0.1.1...v0.1.2
[0.1.1]: https://github.com/oviron/yandex-station-mcp/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/oviron/yandex-station-mcp/releases/tag/v0.1.0
