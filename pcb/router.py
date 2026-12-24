"""A small two-layer maze router for pcb/generate_pcb.py (needs numpy and gcc;
the search itself is in router.c).

It works on a 0.2 mm grid. For each net it blocks every cell where a track
would come too close to other copper, a hole or the board's edge, then finds
the cheapest path from the net's finished part to its next pad. If a net can't
be routed, it goes first on the next try. KiCad's own design rules check has
the last word on the result.
"""
import ctypes
import os
import subprocess
import tempfile

import numpy as np

STEP = 0.2
VIA_COST = 12.0                 # in grid steps: vias only where they save a lot


_tmp = tempfile.TemporaryDirectory()
subprocess.run(["gcc", "-O2", "-shared", "-fPIC", "-o", _tmp.name + "/router.so",
                os.path.join(os.path.dirname(os.path.abspath(__file__)), "router.c")], check=True)
_C = ctypes.CDLL(_tmp.name + "/router.so")


class Router:
    def __init__(self, width, height, clearance=0.2, edge=0.5, via=(0.8, 0.4)):
        self.nx, self.ny = round(width / STEP) + 1, round(height / STEP) + 1
        self.x = np.arange(self.nx) * STEP
        self.y = np.arange(self.ny) * STEP
        self.clearance, self.edge, self.via = clearance, edge, via
        self.width, self.height = width, height
        self.copper = []        # (net, layer or None for both, x1, y1, x2, y2, half width)
        self.keepout = []       # (x1, y1, x2, y2, margin) for holes and cut-outs, both layers
        self.pads = {}          # net -> [(layer or None, x1, y1, x2, y2)]

    def add_pad(self, net, layer, box):
        x1, y1, x2, y2 = box
        self.copper.append((net, layer, x1, y1, x2, y2, 0.0))
        self.pads.setdefault(net, []).append((layer, x1, y1, x2, y2))

    def add_line(self, net, layer, x1, y1, x2, y2, w):
        self.copper.append((net, layer, x1, y1, x2, y2, w / 2))

    def _stamp(self, mask, x1, y1, x2, y2, r, line):
        """Block cells within r of a box, or of a line from (x1,y1) to (x2,y2)."""
        lo_x, hi_x = min(x1, x2) - r, max(x1, x2) + r
        lo_y, hi_y = min(y1, y2) - r, max(y1, y2) + r
        i1, i2 = max(0, int(np.floor(lo_x / STEP))), min(self.nx, int(np.ceil(hi_x / STEP)) + 1)
        j1, j2 = max(0, int(np.floor(lo_y / STEP))), min(self.ny, int(np.ceil(hi_y / STEP)) + 1)
        if i1 >= i2 or j1 >= j2:
            return
        X, Y = np.meshgrid(self.x[i1:i2], self.y[j1:j2], indexing="ij")
        if line:
            dx, dy = x2 - x1, y2 - y1
            n = dx * dx + dy * dy
            t = np.clip(((X - x1) * dx + (Y - y1) * dy) / n, 0, 1) if n else 0
            d = np.hypot(X - x1 - t * dx, Y - y1 - t * dy)
        else:
            d = np.hypot(np.maximum(np.maximum(x1 - X, X - x2), 0),
                         np.maximum(np.maximum(y1 - Y, Y - y2), 0))
        mask[i1:i2, j1:j2] |= d < r - 1e-6

    def blocked(self, net, w):
        """(track masks for the two layers, via mask) for a net of width w."""
        m = [np.zeros((self.nx, self.ny), bool) for _ in range(2)]
        v = np.zeros((self.nx, self.ny), bool)
        vr = self.via[0] / 2
        for mask, r in ((m[0], w / 2), (m[1], w / 2), (v, vr)):
            e = self.edge + r
            mask[(self.x < e) | (self.x > self.width - e), :] = True
            mask[:, (self.y < e) | (self.y > self.height - e)] = True
            for x1, y1, x2, y2, margin in self.keepout:
                self._stamp(mask, x1, y1, x2, y2, margin + r, False)
        for n, layer, x1, y1, x2, y2, h in self.copper:
            if n == net:
                if layer is None:       # never drill a via into the net's own through pads
                    self._stamp(v, x1, y1, x2, y2, 0.3 + self.via[1] * (1 if h else 0.5), h > 0)
                continue
            for k in (0, 1):
                if layer is None or layer == k:
                    self._stamp(m[k], x1, y1, x2, y2, h + w / 2 + self.clearance, h > 0)
            self._stamp(v, x1, y1, x2, y2, h + vr + self.clearance, h > 0)
        for n, layer, x1, y1, x2, y2 in ((n, *p) for n, ps in self.pads.items() for p in ps):
            if layer is not None:       # and none in surface pads: solder would run down it
                self._stamp(v, x1, y1, x2, y2, vr, False)
        return m, v

    def cells(self, pad):
        """Grid cells well inside a pad (at least the one nearest its middle)."""
        layer, x1, y1, x2, y2 = pad
        cx, cy = round((x1 + x2) / 2 / STEP), round((y1 + y2) / 2 / STEP)
        out = {(cx, cy)}
        m = 0.3
        for i in range(int(np.ceil((x1 + m) / STEP)), int((x2 - m) / STEP) + 1):
            for j in range(int(np.ceil((y1 + m) / STEP)), int((y2 - m) / STEP) + 1):
                out.add((i, j))
        return [(k, i, j) for i, j in out for k in ((0, 1) if layer is None else (layer,))]

    def path(self, m, v, sources, targets):
        n = self.nx * self.ny
        num = lambda cells: np.array(sorted(k * n + i * self.ny + j for k, i, j in cells), np.int32)
        src, dst, out = num(sources), num(targets), np.zeros(20000, np.int32)
        mask, via = np.stack(m).astype(np.uint8), v.astype(np.uint8)
        ptr = lambda a: a.ctypes.data_as(ctypes.c_void_p)
        length = _C.find_path(self.nx, self.ny, ptr(mask), ptr(via), ctypes.c_float(VIA_COST),
                              ptr(src), len(src), ptr(dst), len(dst), ptr(out), len(out))
        return [(int(s) // n, int(s) % n // self.ny, int(s) % n % self.ny)
                for s in out[:length][::-1]] or None

    def drop(self, net, w=0.25, skip=()):
        """Give each surface pad of a net with a copper pour a short track to its own via.
        skip: indexes of pads that are already connected. Returns (tracks, vias) as route() does."""
        tracks, vias = [], []
        for i, pad in enumerate(self.pads[net]):
            if pad[0] is None or i in skip:
                continue
            m, v = self.blocked(net, w)
            i1, i2 = (max(0, round((pad[k] - 6) / STEP)) for k in (1, 2))
            far = [(1, a, b) for a, b in zip(*np.nonzero(~v[i1:i1 + 80, i2:i2 + 80]))]
            p = self.path(m, v, self.cells(pad), [(1, a + i1, b + i2) for _, a, b in far])
            assert p, f"no room for a via at {net} pad {i}"
            top = [q for q in p if q[0] == 0]
            for a, b in zip(top, top[1:]):
                seg = (net, 0, a[1] * STEP, a[2] * STEP, b[1] * STEP, b[2] * STEP, w)
                tracks.append(seg)
                self.add_line(*seg)
            x, y = p[-1][1] * STEP, p[-1][2] * STEP
            vias.append((net, x, y))
            self.copper.append((net, None, x, y, x, y, self.via[0] / 2))
        return tracks, vias

    def route(self, nets, widths, joined=(), avoid=(), tries=12):
        """nets: names in order. joined: {net: [[pad indexes already connected], ...]}.
        avoid: (net, pad index) of joined pads that new tracks must not start from.
        Returns ([(net, layer, x1, y1, x2, y2, width)], [(net, x, y)])."""
        order, base = list(nets), len(self.copper)
        for attempt in range(tries):
            del self.copper[base:]
            tracks, vias, failed = [], [], None
            for net in order:
                pads, w = self.pads[net], widths(net)
                groups = [list(g) for g in dict(joined).get(net, [])]
                used = {i for g in groups for i in g}
                groups += [[i] for i in range(len(pads)) if i not in used]
                groups = [{c for i in g if len(g) == 1 or (net, i) not in avoid
                           for c in self.cells(pads[i])} for g in groups]
                while len(groups) > 1:
                    m, v = self.blocked(net, w)
                    src = groups.pop(0)
                    p = self.path(m, v, src, set().union(*groups))
                    use = w
                    if p is None and w > 0.25:      # too wide to leave a fine-pitch pin
                        use = 0.25
                        m, v = self.blocked(net, use)
                        p = self.path(m, v, src, set().union(*groups))
                    if p is None:
                        failed = net
                        break
                    hit = next(g for g in groups if p[-1] in g)
                    groups.remove(hit)
                    groups.insert(0, src | hit | set(p))
                    start = p[0]
                    for a, b, c in zip(p, p[1:], p[2:] + [None]):
                        if a[0] != b[0]:
                            vias.append((net, a[1] * STEP, a[2] * STEP))
                            r = self.via[0] / 2
                            self.copper.append((net, None, a[1] * STEP, a[2] * STEP,
                                                a[1] * STEP, a[2] * STEP, r))
                            start = b
                            continue
                        straight = (c and c[0] == b[0] and
                                    (c[1] - b[1], c[2] - b[2]) == (b[1] - a[1], b[2] - a[2]))
                        if not straight:
                            seg = (net, a[0], start[1] * STEP, start[2] * STEP,
                                   b[1] * STEP, b[2] * STEP, use)
                            tracks.append(seg)
                            self.add_line(*seg)
                            start = b
                if failed:
                    break
            if not failed:
                return tracks, vias
            print(f"  try {attempt + 1}: no room for {failed}; routing it earlier", flush=True)
            order.remove(failed)
            order.insert(0, failed)
        raise SystemExit(f"could not route {failed}")
