"""HTTP routes for legends_boot player tickets (Steve's fork).

POST /api/lb/ticket  (signed in as the room's DM) body {"room": "...", "player": "lb-..."}
GET  /api/lb/redeem?ticket=...  (no sign-in) signs the player in and redirects to the game
"""

import secrets
import urllib.parse

from aiohttp import web
from aiohttp_security import remember

from ...auth import get_authorized_user
from ...db.db import db
from ...db.models.player_room import PlayerRoom
from ...db.models.room import Room
from ...db.models.user import User
from ...lb_tickets import TicketStore, valid_player_name
from ...logs import logger
from ...models.role import Role

ticket_store = TicketStore(ttl_seconds=120)


async def issue_ticket(request: web.Request):
    dm = await get_authorized_user(request)
    data = await request.json()
    room_name = str(data.get("room", ""))
    player_name = str(data.get("player", ""))
    if not valid_player_name(player_name):
        return web.HTTPBadRequest(reason="player must match lb-[a-z0-9_-]{1,40}")
    room = Room.get_or_none((Room.name == room_name) & (Room.creator == dm))
    if room is None:
        return web.HTTPNotFound(reason="room not found for this DM")

    with db.atomic():
        user = User.by_name(player_name)
        if user is None:
            user = User.create_new(player_name, secrets.token_urlsafe(32))
        else:
            if user == room.creator:
                return web.HTTPForbidden(reason="the DM cannot get a player ticket")
            for joined in user.rooms_joined:
                if joined.room.creator != dm:
                    return web.HTTPForbidden(reason="player belongs to another DM")
        pr = PlayerRoom.get_or_none(player=user, room=room)
        if pr is None:
            query = PlayerRoom.select().where(PlayerRoom.room == room)
            try:
                loc = query.where(PlayerRoom.role == Role.PLAYER)[0].active_location
            except IndexError:
                loc = query.where(PlayerRoom.role == Role.DM)[0].active_location
            PlayerRoom.create(player=user, room=room, role=Role.PLAYER, active_location=loc)
        elif pr.role != Role.PLAYER:
            pr.role = Role.PLAYER
            pr.save()

    ticket = ticket_store.issue(player_name, dm.name, room.name)
    logger.info(f"lb ticket issued for {player_name} in {room.name}")
    return web.json_response(
        {
            "ticket": ticket,
            "path": "/api/lb/redeem?ticket=" + ticket,
            "expiresIn": ticket_store.ttl_seconds,
        }
    )


async def redeem_ticket(request: web.Request):
    entry = ticket_store.redeem(request.query.get("ticket", ""))
    if entry is None:
        return web.HTTPForbidden(reason="ticket invalid, used or expired")
    user = User.by_name(entry.player)
    if user is None:
        return web.HTTPForbidden(reason="ticket invalid, used or expired")
    creator = urllib.parse.quote(entry.creator, safe="")
    room = urllib.parse.quote(entry.room, safe="")
    response = web.HTTPFound(f"/game/{creator}/{room}")
    await remember(request, response, user.name)
    user.update_last_login()
    logger.info(f"lb ticket redeemed for {user.name}")
    return response

