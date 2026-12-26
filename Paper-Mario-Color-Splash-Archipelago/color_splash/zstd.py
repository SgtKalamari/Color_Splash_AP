"""Small pure-Python Zstandard decoder (RFC 8878), so the world needs no extra packages.
Supports everything a .wua archive uses. No dictionaries. Checksums are skipped."""


class ZstdError(ValueError):
    pass


class _Back:
    """Reads bits backwards from the end of a byte range, as FSE and Huffman streams require."""
    __slots__ = ("v", "n")

    def __init__(self, b: bytes) -> None:
        if not b or not b[-1]:
            raise ZstdError("bad bitstream")
        self.n = len(b) * 8 - (9 - b[-1].bit_length())   # drop padding and the marker bit
        self.v = int.from_bytes(b, "little")

    def take(self, k: int) -> int:
        self.n -= k
        n = self.n
        if n >= 0:
            return self.v >> n & (1 << k) - 1
        return (self.v << -n) & (1 << k) - 1 if n > -k else 0


def _fse_header(b: bytes, p: int, max_log: int) -> tuple[list[int], int, int]:
    v, bit = int.from_bytes(b[p:p + 512], "little"), 4
    log = (v & 15) + 5
    if log > max_log:
        raise ZstdError("bad table")
    left, probs = (1 << log) + 1, []
    while left > 1:
        bits = left.bit_length()
        val = v >> bit & (1 << bits) - 1
        low = (1 << bits - 1) - 1
        thresh = (1 << bits) - 1 - left
        if val & low < thresh:
            val &= low
            bit += bits - 1
        else:
            bit += bits
            if val > low:
                val -= thresh
        prob = val - 1
        left -= abs(prob)
        probs.append(prob)
        if prob == 0:
            while True:
                r = v >> bit & 3
                bit += 2
                probs += [0] * r
                if r != 3:
                    break
    if left != 1:
        raise ZstdError("bad table")
    return probs, log, p + (bit + 7) // 8


def _fse_table(probs: list[int], log: int) -> list[tuple[int, int, int]]:
    size = 1 << log
    sym, high = [0] * size, size
    for s, c in enumerate(probs):
        if c == -1:
            high -= 1
            sym[high] = s
    pos, step, mask = 0, (size >> 1) + (size >> 3) + 3, size - 1
    for s, c in enumerate(probs):
        for _ in range(max(c, 0)):
            sym[pos] = s
            pos = pos + step & mask
            while pos >= high:
                pos = pos + step & mask
    nxt, out = [1 if c == -1 else c for c in probs], []
    for s in sym:
        x = nxt[s]
        nxt[s] += 1
        nb = log - (x.bit_length() - 1)
        out.append((s, nb, (x << nb) - size))
    return out


def _huff_tree(b: bytes, p: int) -> tuple[tuple[list, int], int]:
    h = b[p]
    p += 1
    if h >= 128:
        n = h - 127
        w = [b[p + (i >> 1)] >> (0 if i & 1 else 4) & 15 for i in range(n)]
        p += (n + 1) // 2
    else:
        end = p + h
        probs, log, q = _fse_header(b[:end], p, 6)
        t, r, w = _fse_table(probs, log), _Back(b[q:end]), []
        s1, s2 = r.take(log), r.take(log)
        while True:
            sy, nb, base = t[s1]
            w.append(sy)
            if r.n < nb:
                w.append(t[s2][0])
                break
            s1 = base + r.take(nb)
            sy, nb, base = t[s2]
            w.append(sy)
            if r.n < nb:
                w.append(t[s1][0])
                break
            s2 = base + r.take(nb)
        p = end
    total = sum(1 << x - 1 for x in w if x)
    if not total:
        raise ZstdError("bad tree")
    bits = total.bit_length()
    rest = (1 << bits) - total
    if rest & rest - 1:
        raise ZstdError("bad tree")
    w.append(rest.bit_length())
    table: list = []
    for weight in range(1, bits + 1):
        for s, x in enumerate(w):
            if x == weight:
                table += [(s, bits + 1 - weight)] * (1 << weight - 1)
    return (table, bits), p


def _huff_stream(b: bytes, tree: tuple[list, int], n: int) -> bytearray:
    table, mb = tree
    if not b or not b[-1]:
        raise ZstdError("bad stream")
    out, mask = bytearray(), (1 << mb) - 1
    have = b[-1].bit_length() - 1
    acc, p = b[-1] & (1 << have) - 1, len(b) - 1
    for _ in range(n):
        if have < mb:
            k = min(p, 32)
            acc = acc << 8 * k | int.from_bytes(b[p - k:p], "little")
            p -= k
            have += 8 * k
        s, used = table[(acc >> have - mb if have >= mb else acc << mb - have) & mask]
        out.append(s)
        have -= used
        if have < 0:
            raise ZstdError("bad stream")
        acc &= (1 << have) - 1
    return out


_LL = [(i, 0) for i in range(16)] + [(16, 1), (18, 1), (20, 1), (22, 1), (24, 2), (28, 2), (32, 3), (40, 3), (48, 4), (64, 6)] + \
      [(1 << i, i) for i in range(7, 17)]
_ML = [(i + 3, 0) for i in range(32)] + [(35, 1), (37, 1), (39, 1), (41, 1), (43, 2), (47, 2), (51, 3), (59, 3), (67, 4), (83, 4),
                                         (99, 5)] + [((1 << i) + 3, i) for i in range(7, 17)]
_OF = [(1 << i, i) for i in range(32)]
_DEF = [([4, 3, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 1, 1, 1, 2, 2, 2, 2, 2, 2, 2, 2, 2, 3, 2, 1, 1, 1, 1, 1, -1, -1, -1, -1], 6),
        ([1, 1, 1, 1, 1, 1, 2, 2, 2, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, -1, -1, -1, -1, -1], 5),
        ([1, 4, 3, 2, 2, 2, 2, 2, 2] + [1] * 37 + [-1] * 7, 6)]
_LOGS = (9, 8, 9)


def decompress(b: bytes) -> bytes:
    if b[:4] != b"\x28\xb5\x2f\xfd":
        raise ZstdError("not zstd data")
    d = b[4]
    p = 5 + (not d & 32) + (0, 1, 2, 4)[d & 3] + ((1 if d & 32 else 0), 2, 4, 8)[d >> 6]
    out, tree, tables, rep = bytearray(), None, [None] * 3, [1, 4, 8]
    while True:
        head = int.from_bytes(b[p:p + 3], "little")
        p += 3
        kind, size = head >> 1 & 3, head >> 3
        if kind == 0:
            out += b[p:p + size]
            p += size
        elif kind == 1:
            out += b[p:p + 1] * size
            p += 1
        elif kind == 2:
            tree = _block(b[p:p + size], out, tree, tables, rep)
            p += size
        else:
            raise ZstdError("bad block")
        if head & 1:
            return bytes(out)


def _block(b: bytes, out: bytearray, tree, tables: list, rep: list[int]):
    t, sf = b[0] & 3, b[0] >> 2 & 3
    if t < 2:
        hl = (1, 2, 1, 3)[sf]
        n = int.from_bytes(b[:hl], "little") >> (3 if hl == 1 else 4)
        if t == 0:
            lit, p = b[hl:hl + n], hl + n
        else:
            lit, p = b[hl:hl + 1] * n, hl + 1
    else:
        hl, w = (3, 3, 4, 5)[sf], (10, 10, 14, 18)[sf]
        v = int.from_bytes(b[:hl], "little") >> 4
        n, c, p = v & (1 << w) - 1, v >> w, hl
        end = p + c
        if t == 2:
            tree, p = _huff_tree(b, p)
        if tree is None:
            raise ZstdError("missing tree")
        if sf == 0:
            lit = _huff_stream(b[p:end], tree, n)
        else:
            s = [int.from_bytes(b[p + i:p + i + 2], "little") for i in (0, 2, 4)]
            p += 6
            each, lit = (n + 3) // 4, bytearray()
            for i in range(4):
                e = p + s[i] if i < 3 else end
                lit += _huff_stream(b[p:e], tree, each if i < 3 else n - 3 * each)
                p = e
        p = end
    n = b[p]
    p += 1
    if n == 0:
        out += lit
        return tree
    if n == 255:
        n = int.from_bytes(b[p:p + 2], "little") + 0x7F00
        p += 2
    elif n > 127:
        n = (n - 128 << 8) + b[p]
        p += 1
    modes = b[p]
    p += 1
    for i, sh in enumerate((6, 4, 2)):
        m = modes >> sh & 3
        if m == 0:
            tables[i] = (_fse_table(*_DEF[i]), _DEF[i][1])
        elif m == 1:
            tables[i] = ([(b[p], 0, 0)], 0)
            p += 1
        elif m == 2:
            probs, log, p = _fse_header(b, p, _LOGS[i])
            tables[i] = (_fse_table(probs, log), log)
        elif tables[i] is None:
            raise ZstdError("missing table")
    (lt, ll), (ot, ol), (mt, ml) = tables
    r = _Back(b[p:])
    take = r.take
    ls, os_, ms = take(ll), take(ol), take(ml)
    lp = 0
    for i in range(n):
        lc, lb, lx = lt[ls]
        oc, ob, ox = ot[os_]
        mc, mb, mx = mt[ms]
        off = (1 << oc) + take(oc)
        base, e = _ML[mc]
        mlen = base + (take(e) if e else 0)
        base, e = _LL[lc]
        llen = base + (take(e) if e else 0)
        if off > 3:
            off -= 3
            rep[2], rep[1], rep[0] = rep[1], rep[0], off
        else:
            k = off - 1 + (llen == 0)
            off = rep[k] if k < 3 else rep[0] - 1
            if k:
                if k > 1:
                    rep[2] = rep[1]
                rep[1], rep[0] = rep[0], off
        if i < n - 1:
            ls = lx + take(lb)
            ms = mx + take(mb)
            os_ = ox + take(ob)
        out += lit[lp:lp + llen]
        lp += llen
        q = len(out) - off
        if q < 0 or off < 1:
            raise ZstdError("bad offset")
        if off >= mlen:
            out += out[q:q + mlen]
        else:
            out += (bytes(out[q:]) * (mlen // off + 1))[:mlen]
    if r.n:
        raise ZstdError("bad sequences")
    out += lit[lp:]
    return tree
