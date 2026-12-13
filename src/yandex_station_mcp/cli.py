"""Command line: run the MCP server (default) or log in by QR code."""

from __future__ import annotations

import argparse
import sys

from .session import YandexError, config_path, load_account, start_qr_login, wait_qr_login


def _login(args: argparse.Namespace) -> int:
    import segno

    login = start_qr_login()
    qr = segno.make_qr(login.link)
    if args.png:
        qr.save(args.png, scale=10, border=4)
        print(f"QR code saved to {args.png}", file=sys.stderr)
    else:
        qr.terminal(compact=True)
    print(
        "Scan it with the phone camera or the Yandex app and confirm, or open this link:\n"
        f"  {login.link}",
        file=sys.stderr,
    )
    account = wait_qr_login(login, timeout=args.timeout)
    print(f"Logged in as {account['login']}; saved to {config_path()}", file=sys.stderr)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="yandex-station-mcp", description=__doc__)
    sub = parser.add_subparsers(dest="cmd")
    p = sub.add_parser("login", help="log in to a Yandex account by QR code")
    p.add_argument("--png", help="save the QR code as PNG instead of printing it")
    p.add_argument("--timeout", type=float, default=600, help="seconds to wait (default 600)")
    sub.add_parser("status", help="show the stored account")
    args = parser.parse_args(argv)
    try:
        if args.cmd == "login":
            return _login(args)
        if args.cmd == "status":
            acc = load_account()
            print(f"logged in as {acc['login']}" if acc else "not logged in")
            return 0 if acc else 1
    except YandexError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    from .server import mcp

    mcp.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
