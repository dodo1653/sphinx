"""How the mempool explorer draws a confirmed block, reproduced exactly.

The block page of mempool (v3.3.2, the version SHRINCSnet's explorer runs) draws every
transaction of a block as a square on an 86-unit grid:

  * order:  exactly the block's own transaction order, coinbase first (no sorting)
  * size:   side = clamp(round(sqrt(1.1 * vsize / vbytes_per_unit)), 1, 86) units,
            vbytes_per_unit = 1,000,000 / (86 / 1.02)^2 = 140.671
  * place:  first fit: the lowest row first, then the leftmost x where an s x s square
            is free; rows grow upward from the bottom of the canvas
  * colour: the transaction's OWN fee rate (fee / vsize), looked up in fixed levels;
            no interpolation, no CPFP-effective rate

Sources: frontend/src/app/components/block-overview-graph/block-scene.ts and
frontend/src/app/shared/graphs.utils.ts / utils.ts in mempool v3.3.2. Checked square for
square against live screenshots of SHRINCSnet blocks."""
import math

GRID = 86
VBYTES_PER_UNIT = 1_000_000 / (GRID / 1.02) ** 2

FEE_LEVELS = [0, 1, 2, 3, 4, 5, 6, 8, 10, 12, 15, 20, 30, 40, 50, 60, 70, 80, 90, 100, 125, 150, 175,
              200, 250, 300, 350, 400, 500, 600, 700, 800, 900, 1000, 1200, 1400, 1600, 1800, 2000]

COLOURS = ["007d3d", "557d00", "5d7d01", "637d02", "6d7d04", "757d05", "7d7d06", "867d08", "8c7d09",
           "957d0b", "9b7d0c", "a67d0e", "aa7d0f", "b27d10", "bb7d11", "bf7d12", "bf7815", "bf7319",
           "be6c1e", "be6820", "bd6125", "bd5c28", "bc552d", "bc4f30", "bc4a34", "bb4339", "bb3d3c",
           "bb373f", "ba3243", "b92b48", "b9254b", "b8214d", "b71d4f", "b61951", "b41453", "b30e55",
           "b10857", "b00259", "ae005b"]
RGB = [tuple(int(c[i:i + 2], 16) for i in (0, 2, 4)) for c in COLOURS]


def square_size(vsize):
    return max(1, min(GRID, round(math.sqrt(1.1 * vsize / VBYTES_PER_UNIT))))


def size_range(units):
    """The vsizes [lo, hi) that the explorer draws as a square of this side."""
    lo = 0 if units == 1 else (units - 0.5) ** 2 * VBYTES_PER_UNIT / 1.1
    hi = (units + 0.5) ** 2 * VBYTES_PER_UNIT / 1.1
    return lo, hi


def level_of(rate):
    """Index into COLOURS for a fee rate in sat/vB."""
    rate = max(0.0, rate)
    for i, lvl in enumerate(FEE_LEVELS):
        if rate < lvl:
            return i - 1
    return len(COLOURS) - 1


def level_band(level):
    """The fee rates [lo, hi) that draw as this colour level."""
    lo = FEE_LEVELS[level]
    hi = FEE_LEVELS[level + 1] if level + 1 < len(FEE_LEVELS) else 10 ** 9
    return lo, hi


def layout(txs):
    """Place [(vsize, fee), ...] in block order. Returns [(x, y, side, level)], y = 0 at the bottom."""
    used = []  # rows of booleans, grown on demand

    def free(x, y, s):
        for yy in range(y, y + s):
            if yy < len(used):
                row = used[yy]
                if any(row[x:x + s]):
                    return False
        return True

    out = []
    for vsize, fee in txs:
        s = square_size(vsize)
        spot = None
        for y in range(len(used)):
            for x in range(0, GRID - s + 1):
                if free(x, y, s):
                    spot = (x, y)
                    break
            if spot:
                break
        if spot is None:
            spot = (0, len(used))
        x, y = spot
        while len(used) < y + s:
            used.append([False] * GRID)
        for yy in range(y, y + s):
            for xx in range(x, x + s):
                used[yy][xx] = True
        out.append((x, y, s, level_of(fee / vsize if vsize else 0)))
    return out


def render(txs, path, cell=8):
    """Draw a block as the explorer does (dark background, padded squares) to a PNG."""
    from PIL import Image, ImageDraw
    placed = layout(txs)
    rows = max((y + s for _, y, s, _ in placed), default=GRID)
    height = max(GRID, rows)
    img = Image.new("RGB", (GRID * cell, height * cell), (17, 19, 31))
    d = ImageDraw.Draw(img)
    pad = max(1, cell // 5)
    for x, y, s, lvl in placed:
        top = (height - (y + s)) * cell
        d.rectangle([x * cell + pad, top + pad, (x + s) * cell - pad - 1, top + s * cell - pad - 1], fill=RGB[lvl])
    img.save(path)
    return path
