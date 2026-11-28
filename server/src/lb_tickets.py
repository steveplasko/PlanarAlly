"""Single-use, short-lived login tickets for legends_boot players (Steve's fork).

legends_boot (logged in as the DM) asks for a ticket for one player in one room.
The player opens /api/lb/redeem?ticket=... once, within ttl_seconds, and is signed in
with the player-only role. The ticket is removed on first use.
"""

import re
import secrets
import time
from collections.abc import Callable
from dataclasses import dataclass

PLAYER_NAME = re.compile(r"^lb-[a-z0-9_-]{1,40}$")


def valid_player_name(name: str | None) -> bool:
    return bool(PLAYER_NAME.match(name or ""))


@dataclass(frozen=True)
class TicketEntry:
    player: str
    creator: str
    room: str
    expires_at: float


class TicketStore:
    def __init__(self, ttl_seconds: int = 120, clock: Callable[[], float] = time.monotonic):
        self.ttl_seconds = ttl_seconds
        self._clock = clock
        self._tickets: dict[str, TicketEntry] = {}

    def issue(self, player: str, creator: str, room: str) -> str:
        self._purge()
        ticket = secrets.token_urlsafe(32)
        self._tickets[ticket] = TicketEntry(player, creator, room, self._clock() + self.ttl_seconds)
        return ticket

    def redeem(self, ticket: str | None) -> TicketEntry | None:
        entry = self._tickets.pop(ticket or "", None)
        if entry is None:
            return None
        if self._clock() > entry.expires_at:
            return None
        return entry

    def pending(self) -> int:
        self._purge()
        return len(self._tickets)

    def _purge(self) -> None:
        now = self._clock()
        for key in [k for k, v in self._tickets.items() if now > v.expires_at]:
            del self._tickets[key]
