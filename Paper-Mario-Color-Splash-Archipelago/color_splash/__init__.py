from typing import Any

from worlds.LauncherComponents import Component, SuffixIdentifier, Type, components
from worlds.LauncherComponents import launch as launch_component

from .patch import SUFFIX
from .world import ColorSplashWorld as ColorSplashWorld


def launch_client(*args: str) -> None:
    from .client import launch
    launch_component(launch, name="ColorSplashClient", args=args)


def quick_start(*_: Any) -> None:
    launch_client("--quick", "new")


def quick_continue(*_: Any) -> None:
    launch_client("--quick", "continue")


GAME = "Paper Mario Color Splash"
components += [
    Component("Color Splash Client", func=launch_client, component_type=Type.CLIENT, game_name=GAME, supports_uri=True,
              file_identifier=SuffixIdentifier(SUFFIX),
              description="Open a Color Splash patch: sets up Cemu, starts the game and connects."),
    Component("Color Splash Quick Start", func=quick_start, component_type=Type.MISC,
              description="Solo play in one click: generates a new seed from your YAML, hosts it and starts the game."),
    Component("Color Splash Continue", func=quick_continue, component_type=Type.MISC,
              description="Hosts your last Quick Start seed again and starts the game."),
]
