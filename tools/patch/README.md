# Patch builder

`color_splash/patch_template.asm` is generated. Change the game-side code here, not in the `.asm`.

- `cave.py`: the PowerPC code (hooks, mailbox, cutscene skip, item delivery, hints...), written as assembly lines and
  assembled with [Keystone](https://github.com/keystone-engine/keystone). `MB` lists the mailbox fields the client uses.
- `flags.py`: the story flags a new game starts with (the Port Prisma opening) and the starting deck.
- `mkpack.py`: assembles `cave.py` and writes the Cemu patch: the code block at `0x01800000`, the hooks into the game,
  and `$name` placeholders that `cemu.py` fills in for each seed.
- `verify_pack.py`: reads a finished `.asm` back the way Cemu does and checks it against the assembled code.

```sh
pip install keystone-engine
cd tools/patch
python mkpack.py --template ../../color_splash/patch_template.asm
python verify_pack.py ../../color_splash/patch_template.asm
```

When you add a mailbox field, add it to `MB` in `cave.py` and to `MB` in `color_splash/memory.py`. A new `$name`
placeholder goes in `mkpack.py`, `verify_pack.py` and `color_splash/cemu.py`.
