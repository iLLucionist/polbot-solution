"""The channel a turn arrives through (design §3, §4.1)."""

from typing import Literal

# teams_personal is the 1:1 chat, teams_group every other Teams conversation type,
# http the endpoint /v1/chat. LibreChat (M4) adds its own value.
Channel = Literal["teams_personal", "teams_group", "http"]
