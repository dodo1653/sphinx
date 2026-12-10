"""Turn a picture into a block: one chain of pixel transactions per image row.

Position and colour have to be set independently, but the explorer takes position from
block order and colour from each transaction's own fee rate, and a miner orders a block by
fee rate. The way round it: each image row is one CLUSTER, a chain

    funding -> pixel 1 -> pixel 2 -> ... -> pixel 42 -> child

where every pixel pays exactly the fee rate of its colour and the last transaction (the
child, spent through the small P-521 leaf) pays enough that the whole chain is ONE chunk
at row rate R. Bitcoin Core's cluster mempool fills a block chunk by chunk in descending
chunk fee rate, and a chain inside a chunk in chain order. So rows land in descending R
(the first row is the bottom of the picture) and pixels left to right. A chain is one
chunk only if no prefix of it pays more per vbyte than the whole, so R is set above every
row's best prefix rate.

Pixels are size-2 squares (288-799 vB): 42 per row fill units 0-83 of a 2-unit-tall band.
The 2 x 2 gutter left at the right edge would swallow the next row's first square and shift
every row after it, so each chain closes its own band: after its 42 pixels come 1x1
"fillers" (PQC spends without the OP_RETURN, under 288 vB) and the 1x1 child, four cells in
all (three in the bottom band, where the coinbase takes one). The explorer fills 1x1
squares lowest row first, so they land exactly in the gutter. 42 bands fill the 86 x 86
canvas."""
import math

from . import explorer
from .wallet import Wallet, dummy_witness, new_tx, op_return, vsize

COLS = ROWS = 42
KEEP = 1_000            # sats each row's child sends home (above dust)
COINBASE_VSIZE = 222    # the signet coinbase as the explorer sizes it


def measure(data: bytes):
    """vsize of a pixel (PQC leaf, stateful SHRINCS) and of a child (P-521 leaf)."""
    w = Wallet(b"measure", depth=1)
    pqc, ecc = w.tree.leaves["pqc"], w.tree.leaves["ecc"]
    ctrl = 1 + len(pqc.merklebranch)
    px = new_tx([("00" * 32, 0)], [(10_000, w.spk), (0, op_return(data))])
    dummy_witness(px, 628 + 1, len(bytes(pqc.script)), ctrl)
    fl = new_tx([("00" * 32, 0)], [(10_000, w.spk)])
    dummy_witness(fl, 628 + 1, len(bytes(pqc.script)), ctrl)
    ch = new_tx([("00" * 32, 0)], [(KEEP, w.spk)])
    dummy_witness(ch, 132 + 1, len(bytes(ecc.script)), ctrl)
    return vsize(px), vsize(fl), vsize(ch)


def pixel_fee(level, v):
    """Integer fee whose rate (fee / vsize) falls inside the colour's band."""
    lo, hi = explorer.level_band(level)
    target = 0.5 if level == 0 else lo + 0.35 * (hi - lo)
    fee = max(1, round(target * v))
    while explorer.level_of(fee / v) < level:
        fee += 1
    while explorer.level_of(fee / v) > level:
        fee -= 1
    return fee


def load_tonal(image_path, ramp, cols=COLS, rows=ROWS, crop=None, gamma=1.0, dither=True):
    """A photo or engraving by brightness: dark to light onto a ramp of colour levels."""
    from PIL import Image, ImageOps
    img = Image.open(image_path).convert("L")
    if crop:
        img = img.crop(crop)
    img = ImageOps.autocontrast(img, cutoff=1)
    img = ImageOps.fit(img, (cols, rows), Image.LANCZOS)
    n = len(ramp)
    vals = [[(img.getpixel((x, y)) / 255) ** gamma * (n - 1) for x in range(cols)] for y in range(rows)]
    levels = [[0] * cols for _ in range(rows)]
    for y in range(rows):
        for x in range(cols):
            q = max(0, min(n - 1, round(vals[y][x])))
            levels[y][x] = ramp[q]
            if dither:
                err = vals[y][x] - q
                for dx, dy, f in ((1, 0, 7 / 16), (-1, 1, 3 / 16), (0, 1, 5 / 16), (1, 1, 1 / 16)):
                    xx, yy = x + dx, y + dy
                    if 0 <= xx < cols and 0 <= yy < rows:
                        vals[yy][xx] += err * f
    return levels


def load_levels(image_path, cols=COLS, rows=ROWS, max_level=27, background=None, dither=False, sharp=None):
    """Fit a picture into cols x rows and map every pixel to the nearest explorer colour (levels 0..max_level)."""
    from PIL import Image
    img = Image.open(image_path).convert("RGBA")
    bg = background or explorer.RGB[0]
    canvas = Image.new("RGBA", img.size, bg + (255,))
    canvas.alpha_composite(img)
    img = canvas.convert("RGB")
    # contain, centred
    scale = min(cols / img.width, rows / img.height)
    w, h = max(1, round(img.width * scale)), max(1, round(img.height * scale))
    if sharp is None:
        sharp = img.width <= cols * 2 and img.height <= rows * 2
    img = img.resize((w, h), Image.NEAREST if sharp else Image.LANCZOS)
    full = Image.new("RGB", (cols, rows), bg)
    full.paste(img, ((cols - w) // 2, (rows - h) // 2))
    pal = explorer.RGB[: max_level + 1]
    px = [[list(full.getpixel((x, y))) for x in range(cols)] for y in range(rows)]

    def nearest(c):
        r, g, b = c
        best, bd = 0, 1e18
        for i, (pr, pg, pb) in enumerate(pal):
            rm = (r + pr) / 2
            d = (2 + rm / 256) * (r - pr) ** 2 + 4 * (g - pg) ** 2 + (2 + (255 - rm) / 256) * (b - pb) ** 2
            if d < bd:
                best, bd = i, d
        return best

    levels = [[0] * cols for _ in range(rows)]
    for y in range(rows):
        for x in range(cols):
            lvl = nearest(px[y][x])
            levels[y][x] = lvl
            if dither:
                err = [px[y][x][k] - pal[lvl][k] for k in range(3)]
                for dx, dy, f in ((1, 0, 7 / 16), (-1, 1, 3 / 16), (0, 1, 5 / 16), (1, 1, 1 / 16)):
                    xx, yy = x + dx, y + dy
                    if 0 <= xx < cols and 0 <= yy < rows:
                        for k in range(3):
                            px[yy][xx][k] = max(0, min(255, px[yy][xx][k] + err[k] * f))
    return levels


def make_plan(levels, data: bytes, mempool_top=1.0, floor_rate=8.0, step=0.05):
    rows = len(levels)
    v_px, v_fl, v_ch = measure(data)
    lo2, hi2 = explorer.size_range(2)
    assert lo2 <= v_px < hi2, f"pixel vsize {v_px} is not a size-2 square"
    assert explorer.square_size(v_fl) == 1 and explorer.square_size(v_ch) == 1
    chains = []
    worst = 0.0
    for i in range(rows):
        row = levels[rows - 1 - i]          # chain 0 = bottom row of the picture
        # (vsize, fee, kind) for every transaction of the chain but the child
        txs = [(v_px, pixel_fee(l, v_px), "pixel") for l in row]
        fillers = 2 if i == 0 else 3        # + the child = the band's free 1x1 cells
        txs += [(v_fl, pixel_fee(row[-1], v_fl), "filler")] * fillers
        run_f = run_v = 0
        best = 0.0
        for v, f, _ in txs:
            run_f += f
            run_v += v
            best = max(best, run_f / run_v)
        worst = max(worst, best)
        chains.append({"levels": row, "txs": txs, "prefix_max": best})
    base = max(floor_rate, worst * 1.06 + 1, mempool_top * 1.3 + 2)
    total = 0
    for i, c in enumerate(chains):
        R = base + (rows - 1 - i) * step
        size = sum(v for v, _, _ in c["txs"]) + v_ch
        paid = sum(f for _, f, _ in c["txs"])
        child = math.ceil(R * size) - paid
        assert child / v_ch > R
        c.update(R=R, child_fee=child, fund=paid + child + KEEP)
        total += c["fund"]
    return {"rows": rows, "cols": len(levels[0]), "pixel_vsize": v_px, "filler_vsize": v_fl,
            "child_vsize": v_ch, "base_rate": base, "chains": chains, "total_sats": total, "data": data.hex()}


def preview_txs(plan):
    seq = [(COINBASE_VSIZE, 0)]
    for c in plan["chains"]:
        seq += [(v, f) for v, f, _ in c["txs"]]
        seq.append((plan["child_vsize"], c["child_fee"]))
    return seq
