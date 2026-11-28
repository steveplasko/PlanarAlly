"""Read-only player mode for hibernated rooms (Steve's fork, legends_boot bridge).

A room is hibernated while Room.is_locked is true. The DM keeps full control.
Players stay connected but only the handlers listed in READ_ONLY_ALLOWED run for them.
Handlers are keyed by (last module name, function name) because some function
names repeat across modules.
"""

from collections.abc import Callable

READ_ONLY_ALLOWED = frozenset(
    {
        ("location", "_load_location"),
        ("location", "load_location"),
        ("location", "get_location_spawn_info"),
        ("shape", "get_shape"),
        ("shape", "get_shape_info"),
        ("asset", "get_asset_options"),
        ("data_block", "load_datablock"),
        ("groups", "get_group_info"),
        ("initiative", "request_initiatives"),
        ("note", "get_note"),
        ("note", "search_notes"),
        ("note", "get_location_filters"),
        ("note", "get_shape_filters"),
        ("note", "get_tag_filters"),
        ("room", "list_rooms"),
        ("room", "list_owned_rooms"),
        ("client", "set_client_default_options"),
        ("client", "set_client_room_options"),
        ("client", "set_client_location_options"),
        ("client", "set_viewport"),
        ("client", "set_layer"),
        ("client", "set_offset"),
        ("user", "set_colour_history"),
    }
)

_hibernated: dict[int, bool] = {}


def handler_key(fn: Callable) -> tuple[str, str]:
    module = getattr(fn, "__module__", "") or ""
    return (module.rsplit(".", 1)[-1], getattr(fn, "__name__", ""))


def set_hibernated(room_id: int, value: bool) -> None:
    _hibernated[room_id] = bool(value)


def is_hibernated(room_id: int, load: Callable[[], bool]) -> bool:
    if room_id not in _hibernated:
        _hibernated[room_id] = bool(load())
    return _hibernated[room_id]


def blocks(is_dm: bool, hibernated: bool, key: tuple[str, str]) -> bool:
    if is_dm or not hibernated:
        return False
    return key not in READ_ONLY_ALLOWED


def reset() -> None:
    _hibernated.clear()
