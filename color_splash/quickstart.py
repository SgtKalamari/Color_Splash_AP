"""One-click solo play: generate a seed from the player's YAML, host it locally, hand over the patch."""
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Any, Callable

import Utils
from settings import get_settings
from worlds.LauncherComponents import get_exe

from .patch import SUFFIX

GAME = "Paper Mario Color Splash"
Log = Callable[[str], None]


class QuickStartError(Exception):
    pass


def find_yamls(folder: Path) -> list[Path]:
    """Player files that only contain Color Splash."""
    found = []
    for path in sorted(folder.glob("*")):
        if path.suffix.lower() not in (".yaml", ".yml") or not path.is_file():
            continue
        try:
            docs = [d for d in Utils.parse_yamls(path.read_text("utf-8-sig")) if d]
        except Exception:
            continue  # broken or unrelated file: Generate reports those itself
        if docs and all(isinstance(d, dict) and d.get("game") == GAME for d in docs):
            found.append(path)
    return found


def generate(log: Log) -> Path:
    config = get_settings()
    players = Path(Utils.user_path(config.generator.player_files_path))
    output = Path(Utils.user_path(config.general_options.output_path))
    output.mkdir(parents=True, exist_ok=True)
    yamls = find_yamls(players)
    if not yamls:
        raise QuickStartError(f"No Color Splash YAML found in {players}. Create one with the Launcher's Options Creator "
                              "or Generate Template Options, and save it there.")
    log("Generating a new seed from " + ", ".join(p.name for p in yamls) + " ...")
    before = set(output.glob("*.zip"))
    with tempfile.TemporaryDirectory() as temp:
        for p in yamls:
            shutil.copy(p, temp)
        result = subprocess.run(
            [*get_exe("Generate"), "--player_files_path", temp, "--outputpath", str(output), "--multi", "1"],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600,
            creationflags=0x08000000 if sys.platform == "win32" else 0)
    new = sorted(set(output.glob("*.zip")) - before, key=os.path.getmtime)
    if not new:
        tail = result.stdout.decode("utf-8", "replace").strip().splitlines()[-6:]
        raise QuickStartError("Generation failed:\n" + "\n".join(tail))
    return new[-1]


def extract_patch(seed_zip: Path) -> Path:
    with zipfile.ZipFile(seed_zip) as z:
        names = sorted(n for n in z.namelist() if n.endswith(SUFFIX))
        if not names:
            raise QuickStartError(f"{seed_zip.name} contains no Color Splash player.")
        target = seed_zip.parent / os.path.basename(names[0])
        target.write_bytes(z.read(names[0]))
    return target


def _listening(port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


def host(seed_zip: Path, port: int | None = None) -> int:
    """Start a local server in its own window, or reuse the one that is still running. Returns the port."""
    if port and _listening(port):
        return port
    port = port or 38281
    while _listening(port):
        port += 1
    subprocess.Popen([*get_exe("Server"), str(seed_zip), "--host", "localhost", "--port", str(port)],
                     creationflags=0x00000010 if sys.platform == "win32" else 0)
    return port


def prepare(mode: str, log: Log) -> tuple[Path, int]:
    """mode is 'new' or 'continue'. Returns the patch file and server port."""
    last: dict[str, Any] = Utils.persistent_load().get("color_splash", {}).get("last_seed", {})
    if mode == "new":
        seed_zip, port = generate(log), None
    else:
        if not last or not os.path.exists(last["zip"]):
            raise QuickStartError("There is no earlier Quick Start seed to continue. Use Color Splash Quick Start first.")
        seed_zip, port = Path(last["zip"]), last["port"]
    patch = extract_patch(seed_zip)
    port = host(seed_zip, port)
    log(f"Hosting {seed_zip.name} on localhost:{port}")
    Utils.persistent_store("color_splash", "last_seed", {"zip": str(seed_zip), "port": port})
    return patch, port
