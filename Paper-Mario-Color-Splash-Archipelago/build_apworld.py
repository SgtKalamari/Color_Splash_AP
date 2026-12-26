"""Pack the color_splash folder into color_splash.apworld (without tests and caches)."""
import json
import os
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "color_splash")
OUT = os.path.join(HERE, "color_splash.apworld")

with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    for root, dirs, files in os.walk(SRC):
        dirs[:] = sorted(d for d in dirs if d not in ("__pycache__", "test"))
        for name in sorted(files):
            if name.endswith(".pyc"):
                continue
            path = os.path.join(root, name)
            arc = "color_splash/" + os.path.relpath(path, SRC).replace(os.sep, "/")
            if name == "archipelago.json":
                manifest = json.load(open(path, encoding="utf-8"))
                manifest.update(version=7, compatible_version=7)
                z.writestr(arc, json.dumps(manifest, indent=1))
            else:
                z.write(path, arc)
print("wrote", OUT)
