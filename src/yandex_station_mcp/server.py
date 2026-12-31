"""MCP tools for Yandex Stations through the Yandex cloud (works from anywhere)."""

from __future__ import annotations

import functools
import logging
from collections.abc import Awaitable, Callable
from importlib.metadata import version
from typing import Annotated, Any

import httpx
from mcp.types import ToolAnnotations
from pydantic import Field

try:  # mcp >= 2: FastMCP was renamed to MCPServer
    from mcp.server.mcpserver import MCPServer
    from mcp.server.mcpserver.exceptions import ToolError
except ImportError:  # mcp 1.x
    from mcp.server.fastmcp import FastMCP
    from mcp.server.fastmcp.exceptions import ToolError

    def MCPServer(name: str, version: str) -> FastMCP:  # noqa: N802
        server = FastMCP(name)
        server._mcp_server.version = version  # FastMCP has no argument for it
        return server


from .session import Quasar, Session, YandexError, load_account, text_action, tts

READ_ONLY = ToolAnnotations(readOnlyHint=True, openWorldHint=True)
AUDIBLE = ToolAnnotations(destructiveHint=True, idempotentHint=False, openWorldHint=True)

logging.getLogger("httpx").setLevel(logging.WARNING)  # its INFO lines carry login URLs

mcp = MCPServer("yandex-station", version=version("yandex-station-mcp"))
_quasar: Quasar | None = None


class StationError(ToolError):
    """An error whose message the client should see."""


def _tool(annotations: ToolAnnotations) -> Callable[[Callable], Callable]:
    """Register a tool whose errors reach the client: the SDK hides all but ToolError."""

    def decorator(fn: Callable[..., Awaitable[Any]]) -> Callable[..., Awaitable[Any]]:
        @functools.wraps(fn)
        async def run(*args: Any, **kwargs: Any) -> Any:
            try:
                return await fn(*args, **kwargs)
            except ToolError:
                raise
            except YandexError as exc:
                raise StationError(str(exc)) from exc
            except httpx.RequestError as exc:  # the text of a timeout is often empty
                reason = f"{type(exc).__name__} {exc}".strip()
                raise StationError(f"request to Yandex failed: {reason}") from exc
            except Exception as exc:
                raise StationError(f"{type(exc).__name__}: {exc}") from exc

        return mcp.tool(annotations=annotations)(run)

    return decorator


def _get() -> Quasar:
    global _quasar
    if _quasar is None:
        account = load_account()
        if not account or not account.get("x_token"):
            raise StationError("not logged in; run `yandex-station-mcp login` in a terminal")
        _quasar = Quasar(Session(account["x_token"]))
    return _quasar


async def _speaker(ref: str) -> dict[str, Any]:
    speakers = await _get().speakers()
    for s in speakers:
        if s["id"] == ref:
            return s
    low = ref.strip().lower()
    for key in ("name", "room"):
        hits = [s for s in speakers if (s.get(key) or "").lower() == low]
        if len(hits) == 1:
            return hits[0]
    hits = [s for s in speakers if low in s["name"].lower()]
    if len(hits) == 1:
        return hits[0]
    names = [f"{s['name']} ({s['household']}, {s['room']})" for s in speakers]
    raise StationError(f"speaker {ref!r} is ambiguous or unknown; speakers: {names}")


async def _run(ref: str, capability: dict[str, Any], what: str) -> dict[str, Any]:
    sp = await _speaker(ref)
    if not sp["online"]:
        raise StationError(f"{sp['name']} is offline")
    await _get().run(sp["id"], capability)
    return {"speaker": sp["name"], "household": sp["household"], "done": what}


@_tool(READ_ONLY)
async def list_speakers() -> list[dict[str, Any]]:
    """Yandex Stations of the account: id, name, home, room, model platform, online."""
    return await _get().speakers()


@_tool(AUDIBLE)
async def say(
    speaker: Annotated[str, Field(description="Speaker id, name or room")],
    text: Annotated[str, Field(description="What the speaker says aloud", max_length=1000)],
) -> dict[str, Any]:
    """Make a speaker say text aloud. People in the room hear it."""
    return await _run(speaker, tts(text), "said")


@_tool(AUDIBLE)
async def command(
    speaker: Annotated[str, Field(description="Speaker id, name or room")],
    text: Annotated[
        str,
        Field(description="A command as if said to Alice: «включи радио», «стоп», «громче»"),
    ],
) -> dict[str, Any]:
    """Send Alice a text command on a speaker, as if it were spoken to it."""
    return await _run(speaker, text_action(text), f"command: {text}")


@_tool(AUDIBLE)
async def set_volume(
    speaker: Annotated[str, Field(description="Speaker id, name or room")],
    level: Annotated[int, Field(description="Volume 0-10", ge=0, le=10)],
) -> dict[str, Any]:
    """Set a speaker's volume (0-10)."""
    return await _run(speaker, text_action(f"громкость {level}"), f"volume {level}")
