"""The .apcsplash file a generated seed contains for each player."""
import json
import zipfile
import zlib
from typing import Any

from worlds.Files import APPlayerContainer

SUFFIX = ".apcsplash"


def save_key(seed_name: str, slot: int) -> int:
    """Identifies a seed and slot. Built into the patch and stored in the game's save. Never 0."""
    return zlib.crc32(f"{seed_name}|{slot}".encode()) or 1


class ColorSplashContainer(APPlayerContainer):
    game = "Paper Mario Color Splash"
    patch_file_ending = SUFFIX

    def __init__(self, *args: Any, info: dict[str, Any] | None = None, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.info = info or {}

    def write_contents(self, opened_zipfile: zipfile.ZipFile) -> None:
        super().write_contents(opened_zipfile)
        opened_zipfile.writestr("color_splash.json", json.dumps(self.info))

    def read_contents(self, opened_zipfile: zipfile.ZipFile) -> dict[str, Any]:
        manifest = super().read_contents(opened_zipfile)
        self.info = json.loads(opened_zipfile.read("color_splash.json"))
        return manifest
