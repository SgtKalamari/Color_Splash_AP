"""Finds the Color Splash patch inside a running Cemu and talks to it (Windows only)."""
import ctypes
import re
import struct
import sys

MAGIC = b"CSAPRANDMBX8"
MB = {"self": 0xC, "beat": 0x10, "cmd": 0x14, "arg": 0x18, "newcount": 0x1C, "result": 0x20, "mgr": 0x24, "pouch": 0x28,
      "apmode": 0x34, "name": 0x40, "seed": 0x70, "event": 0x74, "opening": 0x78,
      "dialog": 0xA0, "textoff": 0xA8, "hueystate": 0xCC, "hueybuf": 0xD0, "hueyused": 0xD4,
      "fleebase": 0x104, "fleepresses": 0x108, "fleechance": 0x10C}  # the last flee: rate, A presses, final chance
# Know-It-All Toad: the client writes his question and the next hint of each kind, the patch sets SOLD when Mario has paid.
HINT_EMPTY, HINT_READY, HINT_SOLD, HINT_NONE = 0, 1, 2, 3
RANDOM, PROGRESS = 0, 1
HINT_FIELDS = ({"price": 0x90, "state": 0x94, "location": 0x98, "player": 0x9C, "buffer": 0xAC},
               {"price": 0xC4, "state": 0xB4, "location": 0xB8, "player": 0xBC, "buffer": 0xC0})
# bytes; the text area holds the question, the list of answers, and two buffers per kind of hint that take turns
QUESTION_SIZE, ANSWERS_SIZE, HINT_SIZE = 0x200, 0x200, 0x400
HUEY_TEXTS = QUESTION_SIZE + ANSWERS_SIZE + 4 * HINT_SIZE  # followed by two buffers that take turns
NOTE_TEXT, NOTE_SIZE = 0x1C00, 0x200  # the message of the next achievement bar
WM_TEXTS, WM_SLOT = 0x1E00, 0x80  # one name per level on the world map, in the order of LEVEL_CODES
LEVEL_CODES = ("TN R1 R2 R3 R4 RB Y1 Y2 Y3 Y4 YB B1 B2 B3 B4 BB O1 O2 O3 O4 OB G1 G2 G3 G4 GB V1 V2 V3 V4 VB KP "
               "J1 J2 J3 J4 J5 J6 J7 J8").split()
# Six words of named flags, because the game only saves flags that have a name. See patch notes in the setup guide.
SAVE = {"count": 0x754, "flags": 0x758, "seed": 0x75C, "paths": 0x760, "things": 0x768}
SAVE_MAGIC = 0x5AC50000
GF_OFFSET = 0x500
CF_OFFSET, CF_WORDS = 0xF18, 0x29
CMD = {"give": 1, "flag": 2, "coin": 3, "ability": 4, "medallion": 5, "trap": 6, "notify": 7, "slots": 8}
# Where the name of the current map can be read: pointers to follow, then the offset of the text.
MAP_SOURCES = (((0x100B5F40, 0x90, 0x33C), 0),  # what the game's own GetMapId() does
               ((0x100B5EEC, 0xB0), 0x7995),  # map resource loader
               ((0x100B5F54,), 0x10))  # where a loaded save would start
COURSE_SOURCE = ((0x100B5F54,), 0)  # courseName in the save file
MAP_NAME = re.compile(r"(?:Fld_)?([A-Z][A-Z0-9])_\w+")
CAVE_LOW, CAVE_HIGH = 0x01800000, 0x01C00000


class NotReady(Exception):
    """Cemu or the game is not in a usable state. The message is shown to the player."""


def cemu_pid() -> int:
    """Process id of a running Cemu, or 0."""
    if sys.platform != "win32":
        return 0
    from ctypes import wintypes as w
    k = ctypes.WinDLL("kernel32", use_last_error=True)

    class Entry(ctypes.Structure):
        _fields_ = [("dwSize", w.DWORD), ("cntUsage", w.DWORD), ("pid", w.DWORD),
                    ("heap", ctypes.c_size_t), ("module", w.DWORD), ("threads", w.DWORD), ("parent", w.DWORD),
                    ("prio", w.LONG), ("flags", w.DWORD), ("exe", ctypes.c_wchar * 260)]

    k.CreateToolhelp32Snapshot.restype = w.HANDLE
    k.CreateToolhelp32Snapshot.argtypes = [w.DWORD, w.DWORD]
    k.CloseHandle.argtypes = [w.HANDLE]
    k.Process32FirstW.argtypes = k.Process32NextW.argtypes = [w.HANDLE, ctypes.POINTER(Entry)]
    snap = k.CreateToolhelp32Snapshot(2, 0)
    entry = Entry()
    entry.dwSize = ctypes.sizeof(Entry)
    try:
        more = k.Process32FirstW(snap, ctypes.byref(entry))
        while more:
            if entry.exe.lower() == "cemu.exe":
                return entry.pid
            more = k.Process32NextW(snap, ctypes.byref(entry))
    finally:
        k.CloseHandle(snap)
    return 0


class ProcessMemory:
    """Minimal Windows process memory access through ctypes."""

    def __init__(self) -> None:
        if sys.platform != "win32":
            raise NotReady("The client can only attach to Cemu on Windows.")
        from ctypes import wintypes as w
        self.w = w
        self.k = k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.OpenProcess.restype = w.HANDLE
        k.OpenProcess.argtypes = [w.DWORD, w.BOOL, w.DWORD]
        k.CloseHandle.argtypes = [w.HANDLE]
        for f in (k.ReadProcessMemory, k.WriteProcessMemory):
            f.argtypes = [w.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
            f.restype = w.BOOL
        pid = cemu_pid()
        if not pid:
            raise NotReady("Waiting for Cemu to start.")
        # query, read, write, operate
        self.h = k.OpenProcess(0x0400 | 0x0010 | 0x0020 | 0x0008, False, pid)
        if not self.h:
            raise NotReady("Could not open Cemu. If Cemu runs as administrator, run the client the same way.")

    def regions(self):
        """Yield (address, size) of committed, writable memory."""
        w = self.w

        class Info(ctypes.Structure):
            _fields_ = [("base", ctypes.c_size_t), ("alloc", ctypes.c_size_t), ("aprot", w.DWORD), ("part", w.DWORD),
                        ("size", ctypes.c_size_t), ("state", w.DWORD), ("prot", w.DWORD), ("type", w.DWORD), ("pad", w.DWORD)]

        self.k.VirtualQueryEx.argtypes = [w.HANDLE, ctypes.c_void_p, ctypes.POINTER(Info), ctypes.c_size_t]
        self.k.VirtualQueryEx.restype = ctypes.c_size_t
        info, a = Info(), 0
        while a < 0x7FFFFFFF0000 and self.k.VirtualQueryEx(self.h, a, ctypes.byref(info), ctypes.sizeof(info)):
            if info.state == 0x1000 and info.prot in (0x04, 0x40):
                yield info.base, info.size
            a = info.base + info.size

    def read(self, a: int, n: int) -> bytes:
        buf, got = ctypes.create_string_buffer(n), ctypes.c_size_t()
        if not self.k.ReadProcessMemory(self.h, a, buf, n, ctypes.byref(got)) or got.value != n:
            raise NotReady("Lost the connection to Cemu.")
        return buf.raw

    def write(self, a: int, b: bytes) -> None:
        got = ctypes.c_size_t()
        if not self.k.WriteProcessMemory(self.h, a, b, len(b), ctypes.byref(got)) or got.value != len(b):
            raise NotReady("Lost the connection to Cemu.")

    def close(self) -> None:
        if getattr(self, "h", None):
            self.k.CloseHandle(self.h)
            self.h = None


class Game:
    """The game's mailbox and flags. `mem` needs regions(), read(), write() and close()."""

    def __init__(self, mem, hint: int | None = None) -> None:
        self.mem = mem
        self.box = (self._scan(hint + CAVE_LOW, 0x10000) if hint else 0) or self._locate()
        guest = self._u32(self.box + MB["self"])
        if not CAVE_LOW <= guest < CAVE_HIGH:
            raise NotReady("Patch found. Load a save or start a new game to continue.")
        self.base = self.box - guest
        if not self._u32(self.box + MB["apmode"]):
            raise NotReady("The Cemu pack is active, but its Archipelago option is set to Off.")

    def _scan(self, start: int, size: int) -> int:
        """Address of the mailbox in this range, or 0. It is always 256-byte aligned in guest memory."""
        chunk = 0x400000
        for off in range(0, size, chunk):
            try:
                data = self.mem.read(start + off, min(chunk + len(MAGIC), size - off))
            except NotReady:
                return 0
            i = data.find(MAGIC)
            while i >= 0:
                if (start + off + i) % 0x100 == 0:
                    return start + off + i
                i = data.find(MAGIC, i + 1)
        return 0

    def _locate(self) -> int:
        regions = list(self.mem.regions())
        for start, size in regions:  # the patch normally sits at the start of its region
            hit = self._scan(start, min(size, 0x10000))
            if hit:
                return hit
        for start, size in regions:
            hit = self._scan(start, size) if size > 0x10000 else 0
            if hit:
                return hit
        raise NotReady("Cemu is running, but the Color Splash pack is not active in it.")

    def _u32(self, a: int) -> int:
        return struct.unpack(">I", self.mem.read(a, 4))[0]

    def _put(self, a: int, v: int) -> None:
        self.mem.write(a, struct.pack(">I", v & 0xFFFFFFFF))

    @property
    def patch_key(self) -> int:
        """The seed the running patch was made for, or 0 for the standalone pack."""
        return self._u32(self.box + MB["seed"])

    @property
    def opening(self) -> bool:
        """The opening movie of a new game is still playing."""
        return self._u32(self.box + MB["opening"]) != 0

    def summary(self) -> str:
        """For the log, to find out what the game was doing if it crashes."""
        box = {k: self._u32(self.box + MB[k]) for k in ("beat", "opening", "event", "cmd", "result")}
        text = " ".join(f"{k}={v}" for k, v in box.items())
        guest = self._u32(self.box + MB["mgr"])
        if 0x10000000 <= guest < 0x50000000:
            text += " map=" + "|".join(self.map_names())
            text += "".join(f" {k}={self._u32(self.base + guest + SAVE[k]):x}" for k in ("seed", "flags", "count"))
        return text

    @property
    def beat(self) -> int:
        return self._u32(self.box + MB["beat"])

    @property
    def manager(self) -> int:
        guest = self._u32(self.box + MB["mgr"])
        if not 0x10000000 <= guest < 0x50000000:
            raise NotReady("Waiting for the game to load a save.")
        return self.base + guest

    def saved(self, key: str) -> int:
        return self._u32(self.manager + SAVE[key])

    def set_saved(self, key: str, v: int) -> None:
        self._put(self.manager + SAVE[key], v)

    @property
    def save_seed(self) -> int | None:
        """Seed key in the current save, or None if this patch did not mark the save."""
        return self.saved("seed") if self.saved("flags") & 0xFFFFFF00 == SAVE_MAGIC else None

    def mark_save(self, key: int) -> None:
        """Make the current save belong to a seed. Not used for new games: the patch marks those itself."""
        for name in ("count", "things", "paths"):
            self.set_saved(name, 0)
        self._put(self.manager + SAVE["paths"] + 4, 0)
        self.set_saved("seed", key)
        self.set_saved("flags", SAVE_MAGIC | 3)

    def path_bits(self) -> int:
        lo, hi = struct.unpack(">II", self.mem.read(self.manager + SAVE["paths"], 8))
        return lo | hi << 32

    def block(self) -> bytes:
        """The flag manager up to the end of the flags that last until another level is entered."""
        return self.mem.read(self.manager, CF_OFFSET + 4 * CF_WORDS)

    def _text(self, pointers: tuple[int, ...], offset: int) -> str:
        """Text behind a chain of guest pointers, or an empty string. Never fails: chains can be broken while loading."""
        guest = 0
        try:
            for step in pointers:
                guest = self._u32(self.base + guest + step)
                if not (0x10000000 <= guest < 0x50000000 or 0xE0000000 <= guest < 0xF6000000):
                    return ""
            raw = self.mem.read(self.base + guest + offset, 48).split(b"\0")[0]
            return raw.decode("ascii")
        except (NotReady, UnicodeDecodeError):
            return ""

    def map_names(self) -> list[str]:
        """The raw text of every source, for the log."""
        return [self._text(*source) for source in (*MAP_SOURCES, COURSE_SOURCE)]

    def map_id(self) -> str:
        """Internal name of the current map, for example Fld_R1_RollGround. Empty while there is none.
        If only the level is known, the name is like Fld_R1_."""
        for source in MAP_SOURCES:
            name = self._text(*source)
            if MAP_NAME.fullmatch(name):
                return name if name.startswith("Fld_") else "Fld_" + name
        name = self._text(*COURSE_SOURCE)
        return name + "_" if re.fullmatch(r"Fld_[A-Z][A-Z0-9]", name) else ""

    def flag(self, n: int) -> bool:
        return bool(self._u32(self.manager + GF_OFFSET + 4 * (n >> 5)) >> (n & 31) & 1)

    def hint_price(self, kind: int) -> int:
        """Price of the first hint, or 0 when the Toad does not sell this kind."""
        return self._u32(self.box + HINT_FIELDS[kind]["price"])

    @property
    def hints_bought(self) -> int:
        """Random ones only. Counted in the save, in the half of the second path word that no path uses."""
        return self._u32(self.manager + SAVE["paths"] + 4) >> 16

    def hint_state(self, kind: int) -> int:
        return self._u32(self.box + HINT_FIELDS[kind]["state"])

    def set_hint_state(self, kind: int, v: int) -> None:
        self._put(self.box + HINT_FIELDS[kind]["state"], v)

    def hint_offer(self, kind: int) -> tuple[int, int]:
        """(player, location) of the hint in the game."""
        return self._u32(self.box + HINT_FIELDS[kind]["player"]), self._u32(self.box + HINT_FIELDS[kind]["location"])

    @property
    def in_dialog(self) -> bool:
        """The Toad has asked his question and waits for an answer."""
        return self._u32(self.box + MB["dialog"]) != 0

    def _put_text(self, offset: int, text: bytes, size: int) -> None:
        self.mem.write(self.box + self._u32(self.box + MB["textoff"]) + offset, text[:size - 2] + b"\0\0")

    def set_question(self, text: bytes, answers: bytes) -> None:
        self._put_text(QUESTION_SIZE, answers, ANSWERS_SIZE)
        self._put_text(0, text, QUESTION_SIZE)

    def offer_hint(self, kind: int, player: int, location: int, text: bytes) -> None:
        """Put the next hint into the buffer that is not on the screen."""
        fields = HINT_FIELDS[kind]
        buf = 1 - (self._u32(self.box + fields["buffer"]) & 1)
        self._put_text(QUESTION_SIZE + ANSWERS_SIZE + (2 * kind + buf) * HINT_SIZE, text, HINT_SIZE)
        self._put(self.box + fields["buffer"], buf)
        self._put(self.box + fields["player"], player)
        self._put(self.box + fields["location"], location)
        self.set_hint_state(kind, HINT_READY)  # written last

    @property
    def huey_used(self) -> int:
        """How many times Huey was asked for a hint since the game started."""
        return self._u32(self.box + MB["hueyused"])

    @property
    def huey_ready(self) -> bool:
        return self._u32(self.box + MB["hueystate"]) == HINT_READY

    def set_huey(self, text: bytes | None) -> None:
        """What Huey says when he is asked for a hint. None: his own line about the restored Plum Park."""
        if text is not None:
            buf = 1 - (self._u32(self.box + MB["hueybuf"]) & 1)
            self._put_text(HUEY_TEXTS + buf * HINT_SIZE, text, HINT_SIZE)
            self._put(self.box + MB["hueybuf"], buf)
        self._put(self.box + MB["hueystate"], HINT_EMPTY if text is None else HINT_READY)

    def set_note(self, text: bytes) -> None:
        self._put_text(NOTE_TEXT, text, NOTE_SIZE)

    def set_level_name(self, code: str, text: bytes | None) -> None:
        """The name of a level on the world map. None: the game's own."""
        offset = WM_TEXTS + LEVEL_CODES.index(code) * WM_SLOT
        if text is None:
            self.mem.write(self.box + self._u32(self.box + MB["textoff"]) + offset, b"\0\0")
        else:
            self._put_text(offset, text, WM_SLOT)

    @property
    def in_event(self) -> bool:
        return self._u32(self.box + MB["event"]) != 0

    @property
    def medallions(self) -> int:
        """Number of Roshambo medallions, which is also the number of temples on the world map."""
        pouch = self._u32(self.box + MB["pouch"])
        return self._u32(self.base + pouch + 0x570) if pouch else 0

    @property
    def story(self) -> int:
        """Story progress byte of the save (17 = the opening is over; the ability lock only works from there)."""
        return self.mem.read(self.manager + 1116, 1)[0]

    @property
    def card_slots(self) -> int:
        """Cards Mario can play per turn (pouch + 0x41C), or 0 while there is no save in memory."""
        pouch = self._u32(self.box + MB["pouch"])
        return self._u32(self.base + pouch + 0x41C) if pouch else 0

    def busy(self) -> bool:
        return self._u32(self.box + MB["cmd"]) != 0

    def result(self) -> int:
        """0 pending, 1 done, 2 refused (for example a full card deck)"""
        return self._u32(self.box + MB["result"])

    def send(self, kind: str, value, new_count: int | None = None) -> None:
        if kind == "give":
            self.mem.write(self.box + MB["name"], value.encode("ascii").ljust(48, b"\0")[:48])
        else:
            self._put(self.box + MB["arg"], value)
        self._put(self.box + MB["newcount"], 0xFFFFFFFF if new_count is None else new_count)
        self._put(self.box + MB["result"], 0)
        self._put(self.box + MB["cmd"], CMD[kind])  # written last: this is what starts the command


def block_flag(block: bytes, n: int) -> bool:
    """Test flag n in the result of Game.block()."""
    base = GF_OFFSET
    if n >= 20000:
        n, base = n - 20000, CF_OFFSET
    return bool(struct.unpack_from(">I", block, base + 4 * (n >> 5))[0] >> (n & 31) & 1)
