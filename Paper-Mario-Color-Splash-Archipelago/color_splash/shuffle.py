"""Reads the player's .wua and builds the optional card and pickup shuffle."""
import collections
import json
import pkgutil
import random
import struct

from .zstd import decompress

FLD = "data/fld/"


class ZArchive:
    BLOCK = 0x10000
    def __init__(self, path):
        self.f = open(path, "rb")
        self.f.seek(0, 2)
        if self.f.tell() < 144:
            raise ValueError("file is too small to be a .wua")
        self.f.seek(-144, 2)
        foot = self.f.read(144)
        q = struct.unpack(">12Q", foot[:96])
        self.sec = [(q[i], q[i + 1]) for i in range(0, 12, 2)]
        if struct.unpack(">II", foot[136:]) != (0x61BF3A01, 0x169F52D6):
            raise ValueError("not a .wua archive this tool understands")
        self.rec, self.names, tree = (self._sec(i) for i in (1, 2, 3))
        self.nodes = [struct.unpack_from(">4I", tree, i) for i in range(0, len(tree), 16)]
        self.files = {}
        self._walk(0, "")
    def _sec(self, i):
        self.f.seek(self.sec[i][0]); return self.f.read(self.sec[i][1])
    def _name(self, o):
        n = self.names[o]; o += 1
        if n & 0x80:
            n = (n & 0x7F) | (self.names[o] << 7); o += 1
        return self.names[o:o + n].decode("utf-8", "replace")
    def _walk(self, i, p):
        a, b, c, d = self.nodes[i]
        if a >> 31:
            self.files[p] = (b | ((d & 0xFFFF) << 32), c | ((d >> 16) << 32)); return
        for k in range(b, b + c):
            n = self._name(self.nodes[k][0] & 0x7FFFFFFF)
            self._walk(k, p + "/" + n if p else n)
    def _block(self, i):
        r = struct.unpack_from(">Q16H", self.rec, (i // 16) * 40); k = i % 16
        self.f.seek(self.sec[0][0] + r[0] + sum(x + 1 for x in r[1:1 + k]))
        b = self.f.read(r[1 + k] + 1)
        return b if len(b) == self.BLOCK else decompress(b)
    def read(self, p):
        o, n = self.files[p]; out = bytearray()
        while n:
            b = self._block(o // self.BLOCK)[o % self.BLOCK:][:n]
            out += b; o += len(b); n -= len(b)
        return bytes(out)

    def close(self):
        self.f.close()


def lz_decompress(s):
    i = 12
    if s[8] != 0x13 or s[i] != 0x11:
        raise ValueError("unexpected compression header")
    size = int.from_bytes(s[i + 1:i + 4], "little"); i += 4
    if not size:
        size = int.from_bytes(s[i:i + 4], "little"); i += 4
    head, o = s[:i], bytearray()
    while len(o) < size:
        fl = s[i]; i += 1
        for b in range(7, -1, -1):
            if len(o) >= size: break
            if not fl >> b & 1:
                o.append(s[i]); i += 1; continue
            x = s[i] >> 4
            if x == 0:
                n = ((s[i] & 15) << 4 | s[i + 1] >> 4) + 0x11; d = (s[i + 1] & 15) << 8 | s[i + 2]; i += 3
            elif x == 1:
                n = ((s[i] & 15) << 12 | s[i + 1] << 4 | s[i + 2] >> 4) + 0x111; d = (s[i + 2] & 15) << 8 | s[i + 3]; i += 4
            else:
                n = x + 1; d = (s[i] & 15) << 8 | s[i + 1]; i += 2
            d += 1; p = len(o) - d
            if p < 0: raise ValueError("corrupt compressed data")
            if d >= n: o += o[p:p + n]
            else:
                for k in range(n): o.append(o[p + k])
    return bytes(o[:size]), bytes(head)

def lz_compress(d, head):
    """Same size in = same header out, so the original header is reused."""
    d = bytes(d); n = len(d); out = bytearray(head); i = 0
    table = collections.defaultdict(lambda: collections.deque(maxlen=12))
    def add(p):
        if p + 3 <= n: table[d[p:p + 3]].append(p)
    while i < n:
        fp = len(out); out.append(0); fl = 0
        for b in range(7, -1, -1):
            if i >= n: break
            best = pos = 0; lim = min(n - i, 0x1000)
            for p in reversed(table.get(d[i:i + 3], ())):
                if i - p > 0x1000: break
                l = 3
                while l + 16 <= lim and d[p + l:p + l + 16] == d[i + l:i + l + 16]: l += 16
                while l < lim and d[p + l] == d[i + l]: l += 1
                l = min(l, lim)
                if l > best: best, pos = l, p
                if best >= 256: break
            if best < 3:
                out.append(d[i]); add(i); i += 1; continue
            fl |= 1 << b; q = i - pos - 1
            if best <= 16: out += bytes([(best - 1) << 4 | q >> 8, q & 255])
            elif best <= 0x110:
                l = best - 0x11; out += bytes([l >> 4, (l & 15) << 4 | q >> 8, q & 255])
            else:
                l = best - 0x111; out += bytes([0x10 | l >> 12, l >> 4 & 255, (l & 15) << 4 | q >> 8, q & 255])
            for p in range(i, i + best): add(p)
            i += best
        out[fp] = fl
    return bytes(out)


class Elf:
    def __init__(self, b):
        self.b = bytearray(b)
        if b[:4] != b"\x7fELF": raise ValueError("not an ELF table")
        sho, = struct.unpack_from(">I", b, 32); n, = struct.unpack_from(">H", b, 48)
        self.sh = [struct.unpack_from(">10I", b, sho + 40 * i) for i in range(n)]
        st = next(h for h in self.sh if h[1] == 2); so = self.sh[st[6]][4]
        self.sym = []
        for i in range(st[5] // 16):
            a, v, z, inf, _, x = struct.unpack_from(">IIIBBH", b, st[4] + 16 * i)
            self.sym.append((bytes(b[so + a:b.index(b"\0", so + a)]).decode("latin1"), v, z, inf >> 4, x))
        self.rel = {}
        for h in self.sh:
            if h[1] != 4: continue
            for o in range(h[4], h[4] + h[5], 12):
                r, info, add = struct.unpack_from(">IIi", b, o); y = self.sym[info >> 8]
                if 0 < y[4] < 0xFF00:
                    self.rel[self.sh[h[7]][4] + r] = (o, self.sh[y[4]][4] + y[1] + add)
    def u32(self, o): return struct.unpack_from(">I", self.b, o)[0]
    def ptr(self, o):
        r = self.rel.get(o); return r[1] if r else None
    def cstr(self, o):
        return bytes(self.b[o:self.b.index(0, o)]).decode("latin1")
    def s(self, o):
        p = self.ptr(o); return None if p is None else self.cstr(p)
    def table(self, prefix):
        for n, v, z, bind, x in self.sym:
            if bind == 1 and n.startswith(prefix + "__") and 0 < x < 0xFF00:
                return self.sh[x][4] + v, z
        raise ValueError("table not found: " + prefix)
    def target(self, o):
        """Raw relocation target (symbol + addend) for a pointer slot."""
        r = self.rel[o][0]; return bytes(self.b[r + 4:r + 12])
    def retarget(self, o, raw):
        r = self.rel[o][0]; self.b[r + 4:r + 12] = raw


# Cards that stay where the game puts them (none: a fight that needs a card can be left and come back to).
KEEP: set[str] = set()


def shuffle(entries: list, elfs: dict, rng: random.Random) -> list[tuple[str, str, str]]:
    """Shuffle by swapping. A table can only point at names it already contains, so a swap is made
    only when both tables hold the other's name. Sizes never change, which keeps content.table valid.
    Returns (place, new, old)."""
    read = [elfs[f].cstr(elfs[f].ptr(o)) if kind == "s" else elfs[f].s(elfs[f].ptr(o)) for f, o, _, kind in entries]
    now, raw, n = list(read), collections.defaultdict(dict), len(entries)
    for (f, o, _, _k), v in zip(entries, read):
        raw[f].setdefault(v, elfs[f].target(o))
    for _ in range(n * 60):
        a, b = rng.randrange(n), rng.randrange(n)
        fa, fb = entries[a][0], entries[b][0]
        if now[b] in raw[fa] and now[a] in raw[fb]:
            now[a], now[b] = now[b], now[a]
    for (f, o, _, _k), v in zip(entries, now):
        elfs[f].retarget(o, raw[f][v])
    return [(w, v, old) for (_, _, w, _k), v, old in zip(entries, now, read)]


def build(wua: str, seed: str, categories: list[str]) -> tuple[dict[str, bytes], list[str]]:
    """Returns {path under content/: file data} and spoiler lines."""
    table = json.loads(pkgutil.get_data(__package__, "slots.json"))
    names = table["files"]
    z = ZArchive(wua)
    try:
        hit = [p for p in z.files if p.endswith("content/" + FLD + "data_item.elf.lz")]
        if not hit:
            raise ValueError("this file is not Paper Mario: Color Splash")
        root = hit[0][:-len(FLD + "data_item.elf.lz")]
        used = sorted({e[0] for c in categories for e in table[c]})
        elfs, heads, before = {}, {}, {}
        for i in used:
            data, heads[i] = lz_decompress(z.read(root + FLD + names[i] + ".lz"))
            if len(data) != table["sizes"][i]:
                raise ValueError("this is a different version of the game (US, no update needed)")
            elfs[i], before[i] = Elf(data), data
    finally:
        z.close()
    spoiler = []
    for c in categories:
        result = shuffle([e for e in table[c] if e[2] not in KEEP], elfs, random.Random(f"{seed}|{c}"))
        spoiler += ["", f"== {c}"] + [f"{w:<52} {v}" + ("" if v == old else f"   (was {old})") for w, v, old in result]
    files = {}
    for i, e in elfs.items():
        if bytes(e.b) != before[i]:
            files[FLD + names[i] + ".lz"] = lz_compress(e.b, heads[i])
    return files, spoiler
