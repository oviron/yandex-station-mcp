# Changelog

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the versions follow
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.1.0] - 2026-12-31

First release.

### Added

- `list_speakers`: the Yandex Stations of the account with home, room, platform and online state.
- `say`, `command` and `set_volume`: speak text, send Alice a text command, set the volume from 0 to 10. They work
  through the Yandex cloud with one helper scenario per speaker.
- `login` by QR code or link, with `--png` and `--timeout`; `status` shows the stored account.
- Tool annotations that separate reading from actions people can hear.
- Support for MCP SDK 1.x and 2.x on Python 3.11 to 3.14.

[Unreleased]: https://github.com/oviron/yandex-station-mcp/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/oviron/yandex-station-mcp/releases/tag/v0.1.0
