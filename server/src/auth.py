import logging
from functools import wraps
from typing import Literal

from aiohttp import web
from aiohttp_security import authorized_userid
from aiohttp_security.abc import AbstractAuthorizationPolicy

from .db.models.constants import Constants
from .db.models.user import User

logger = logging.getLogger("PlanarAllyServer")


async def get_authorized_user(request: web.Request):
    if (username := await authorized_userid(request)) and (user := User.by_name(username)):
        return user
    raise web.HTTPUnauthorized()


class AuthPolicy(AbstractAuthorizationPolicy):
    async def authorized_userid(self, identity):
        """Retrieve authorized user id.
        Return the user_id of the user identified by the identity
        or 'None' if no user exists related to the identity.
        """
        return identity

    async def permits(self, identity, permission, context=None):
        """Check user permissions.
        Return True if the identity is allowed the permission in the
        current context, else return False.
        """
        return False


def _lb_read_only_blocks(app, sid, fn) -> bool:
    """Steve's fork: players in a hibernated (locked) room are read-only."""
    from . import lb_readonly
    from .db.models.room import Room
    from .models.role import Role

    game = app["state"]["game"]
    if not game.has_sid(sid):
        return False
    pr = game.get(sid)
    room_id = pr.room.id
    hibernated = lb_readonly.is_hibernated(room_id, lambda: Room.get_by_id(room_id).is_locked)
    if lb_readonly.blocks(pr.role == Role.DM, hibernated, lb_readonly.handler_key(fn)):
        logger.info(f"Read-only: blocked {fn.__name__} from {pr.player.name} in hibernated room")
        return True
    return False


def login_required(app, sio, state: Literal["game", "asset", "dashboard"]):
    """
    Decorator that restrict access only for authorized users in a websocket context.
    """

    def real_decorator(fn):
        @wraps(fn)
        async def wrapped(*args, **kwargs):
            sid = args[0]
            if not app["state"]["asset"].has_sid(sid) and not app["state"][state].has_sid(sid):
                await sio.emit("redirect", "/")
                return
            if state == "game" and _lb_read_only_blocks(app, sid, fn):
                return
            return await fn(*args, **kwargs)

        return wrapped

    return real_decorator


def get_secret_token():
    return Constants.get().secret_token


def get_api_token():
    return Constants.get().api_token


@web.middleware
async def token_middleware(request: web.Request, handler):
    try:
        authorization = request.headers["Authorization"]
    except KeyError:
        raise web.HTTPUnauthorized(reason="Missing authorization header")

    if authorization != f"Bearer {get_api_token()}":
        raise web.HTTPForbidden(reason="Invalid authorization header.")

    return await handler(request)
