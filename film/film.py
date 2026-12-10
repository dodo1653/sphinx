"""The SPHINCS demo film: a picture becomes a post-quantum Bitcoin block.

Every frame is drawn from the painter's own code: the same levels, plan, fee rates
and explorer layout that `python -m sphincs_paint paint --levels art/sphinx.json` uses.

  cd painter && python ../film/film.py ../film/sphincs-demo.mp4
"""
import json
import os
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont, ImageOps

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "painter"))
from sphincs_paint import explorer as E, plan as P  # noqa: E402
from sphincs_paint.__main__ import ca_bytes  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
W, H, FPS, LEN = 1920, 1080, 30, 32.0
BG = (13, 15, 24)
PANEL = (17, 19, 31)
TEXT = (239, 230, 214)
DIM = (139, 140, 156)
GOLD = (214, 168, 79)

SERIF = os.path.join(HERE, "InstrumentSerif.ttf")
F_TITLE = ImageFont.truetype(SERIF, 76)
F_KICK = ImageFont.truetype("C:/Windows/Fonts/seguisb.ttf", 22)
F_BODY = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 30)
F_SMALL = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 24)
F_MONO = ImageFont.truetype("C:/Windows/Fonts/consola.ttf", 21)
F_BIG = ImageFont.truetype("C:/Windows/Fonts/seguisb.ttf", 54)

LEVELS = json.load(open(os.path.join(ROOT, "painter", "art", "sphinx.json")))
PLAN = P.make_plan(LEVELS, ca_bytes(), mempool_top=1.0)
TXS = P.preview_txs(PLAN)
PLACED = E.layout(TXS)
N = 42

# stage: the picture grid (left)
CELL = 21
GX, GY = 99, 99
# stage: the explorer canvas
ECELL = 10
EX, EY = 110, 110
RX = 1090  # right column


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    return tuple(int(round(x + (y - x) * t)) for x, y in zip(a, b))


def engraving():
    src = Image.open(os.path.join(ROOT, "brand", "sphinx.jpg")).convert("L").crop((100, 160, 800, 860))
    g = ImageOps.autocontrast(src, cutoff=1).resize((N * CELL, N * CELL), Image.LANCZOS)
    return ImageOps.colorize(g, (22, 19, 14), (236, 227, 209))


ENGR = engraving()


def grid_image(alpha_of, dim_of=None):
    """The 42 x 42 picture as tiles; alpha_of(x, y) in 0..1 per tile (y = 0 at the top)."""
    img = Image.new("RGBA", (N * CELL, N * CELL), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for y in range(N):
        for x in range(N):
            a = alpha_of(x, y)
            if a <= 0:
                continue
            c = E.RGB[LEVELS[y][x]]
            if dim_of:
                c = mix(PANEL, c, dim_of(x, y))
            s = CELL * (0.55 + 0.45 * a)
            cx, cy = x * CELL + CELL / 2, y * CELL + CELL / 2
            d.rectangle([cx - s / 2 + 1.5, cy - s / 2 + 1.5, cx + s / 2 - 1.5, cy + s / 2 - 1.5], fill=c + (int(255 * a),))
    return img


def explorer_image(n):
    img = Image.new("RGB", (86 * ECELL, 86 * ECELL), PANEL)
    d = ImageDraw.Draw(img)
    for x, y, s, lvl in PLACED[:n]:
        top = (86 - (y + s)) * ECELL
        d.rectangle([x * ECELL + 2, top + 2, (x + s) * ECELL - 3, top + s * ECELL - 3], fill=E.RGB[lvl])
    return img


def text_block(d, t, t0, t1, kicker, title, body, extra=None):
    """Right-column copy: fades and rises in at t0, fades out at t1."""
    a = ease((t - t0) / 0.45) * (1 - ease((t - t1 + 0.35) / 0.35))
    if a <= 0:
        return 0
    dy = int(18 * (1 - ease((t - t0) / 0.45)))
    y = 300 + dy
    d.text((RX, y), kicker, font=F_KICK, fill=mix(BG, GOLD, a))
    y += 46
    for line in title.split("\n"):
        d.text((RX, y), line, font=F_TITLE, fill=mix(BG, TEXT, a))
        y += 82
    y += 22
    for line in body.split("\n"):
        d.text((RX, y), line, font=F_BODY, fill=mix(BG, DIM, a))
        y += 42
    if extra:
        extra(d, a, y + 30)
    return a


def legend(t, t0):
    rows = [(0, "under 1 sat/vB"), (5, "5 sat/vB"), (10, "15 sat/vB"), (14, "50 sat/vB"), (19, "100 sat/vB")]

    def draw(d, a, y):
        for i, (lvl, label) in enumerate(rows):
            b = a * ease((t - t0 - 0.25 - i * 0.18) / 0.3)
            if b <= 0:
                continue
            d.rectangle([RX, y + i * 48, RX + 30, y + i * 48 + 30], fill=mix(BG, E.RGB[lvl], b))
            d.text((RX + 48, y + i * 48 - 1), label, font=F_SMALL, fill=mix(BG, TEXT, b))
    return draw


ROW0 = PLAN["chains"][0]


def chain_diagram(t, t0):
    pix = [tx for tx in ROW0["txs"] if tx[2] == "pixel"]
    fill = [tx for tx in ROW0["txs"] if tx[2] != "pixel"]

    def draw(d, a, y):
        b = a * ease((t - t0 - 0.3) / 1.2)
        s, gap = 14, 3
        per = 21
        for i, lvl in enumerate(ROW0["levels"]):
            k = ease((t - t0 - 0.3 - i * 0.025) / 0.25) * a
            if k <= 0:
                continue
            r, c = divmod(i, per)
            x, yy = RX + c * (s + gap), y + r * (s + gap + 6)
            d.rectangle([x, yy, x + s, yy + s], fill=mix(BG, E.RGB[lvl], k))
        y2 = y + 2 * (s + gap + 6) + 16
        k = ease((t - t0 - 1.5) / 0.4) * a
        if k > 0:
            for j in range(len(fill)):
                x = RX + j * 13
                d.rectangle([x, y2, x + 8, y2 + 8], fill=mix(BG, E.RGB[E.level_of(fill[j][1] / fill[j][0])], k))
            x = RX + len(fill) * 13 + 22
            d.rectangle([x, y2, x + 8, y2 + 8], fill=mix(BG, (174, 0, 91), k))
            d.text((RX, y2 + 22), f"{len(pix)} pixels  ·  {len(fill)} fillers  ·  1 child", font=F_SMALL, fill=mix(BG, TEXT, k))
            d.text((RX, y2 + 56), f"the child lifts the whole row to {ROW0['R']:.0f} sat/vB", font=F_SMALL, fill=mix(BG, DIM, k))
    return draw


def log_lines():
    out = []
    for r, c in enumerate(PLAN["chains"]):
        n = 0
        for v, f, kind in c["txs"]:
            n += 1
            name = "pixel " if kind == "pixel" else "filler"
            out.append(f"row {r:02d}  {name} {n:02d}  {v:6.2f} vB  {f:>7,} sat  SHRINCS 628 B")
        out.append(f"row {r:02d}  child      {PLAN['child_vsize']:6.2f} vB  {c['child_fee']:>7,} sat  P-521")
    return out


LOG = log_lines()


def terminal(t, t0, t1):
    def draw(d, a, y):
        x0, w, h = RX, 760, 9 * 28 + 28
        d.rectangle([x0, y, x0 + w, y + h], fill=mix(BG, (9, 10, 16), a), outline=mix(BG, (40, 43, 60), a))
        k = ease((t - t0 - 0.2) / (t1 - t0 - 0.6))
        n = int(len(LOG) * k)
        lines = LOG[max(0, n - 9):n]
        for i, ln in enumerate(lines):
            col = TEXT if ln.endswith("P-521") else DIM
            d.text((x0 + 16, y + 14 + i * 28), ln, font=F_MONO, fill=mix(BG, col, a))
        d.text((x0, y + h + 16), f"{n:,} / {len(LOG):,} signed", font=F_SMALL, fill=mix(BG, GOLD, a))
    return draw


def counter(t, t0, dur):
    def draw(d, a, y):
        n = int(len(TXS) * ease((t - t0) / dur))
        d.text((RX, y), f"{n:,}", font=F_BIG, fill=mix(BG, TEXT, a))
        d.text((RX, y + 66), "transactions in the block", font=F_SMALL, fill=mix(BG, DIM, a))
    return draw


def finale(d, a, y):
    for i, ln in enumerate([f"{N * N:,} pixels", f"{N * N:,} SHRINCS signatures", "the $SPHINCS CA in every one"]):
        d.text((RX, y + i * 44), ln, font=F_BODY, fill=mix(BG, TEXT if i < 2 else GOLD, a))


def frame(t):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)

    # ---- stage
    if t < 17.0:
        # engraving, then tiles over it
        ea = ease(t / 0.6) * (1 - ease((t - 4.2) / 1.2))
        if ea > 0:
            img.paste(Image.blend(Image.new("RGB", ENGR.size, BG), ENGR, ea), (GX, GY))
        if t >= 3.0:
            def alpha(x, y):
                return ease((t - 3.0 - (x + (N - y)) / (2 * N) * 2.2) / 0.35)
            dim = None
            if t >= 7.0:
                # rows: only the bottom one bright while it is explained; then signed bottom to top
                if t < 12.0:
                    k = ease((t - 7.0) / 0.6)
                    dim = lambda x, y: 1.0 if y == N - 1 else 1 - 0.75 * k  # noqa: E731
                else:
                    def dim(x, y):
                        row = N - 1 - y
                        return 0.25 + 0.75 * ease((t - 12.4 - row * (4.0 / N)) / 0.25)
            tiles = grid_image(alpha, dim)
            img.paste(tiles, (GX, GY), tiles)
    else:
        n = int(len(TXS) * ease((t - 17.6) / 8.8))
        ex = explorer_image(n)
        k = ease((t - 17.0) / 0.5)
        img.paste(Image.blend(Image.new("RGB", ex.size, BG), ex, k), (EX, EY))

    # ---- right column
    text_block(d, t, 0.2, 3.0, "01  PICTURE", "Any picture.", "SPHINCS fits it to 42 × 42 pixels.")
    text_block(d, t, 3.2, 7.0, "02  COLOUR", "Every colour\nis a fee rate.", "The block explorer colours a\ntransaction by what it pays.", legend(t, 3.2))
    text_block(d, t, 7.2, 12.0, "03  ROWS", "One row,\none chain.", "The miner keeps each chain together,\nin order, left to right.", chain_diagram(t, 7.2))
    text_block(d, t, 12.2, 17.0, "04  SIGN", "Post-quantum\nsignatures.", "Every pixel is its own transaction,\nsigned with a SHRINCS key.", terminal(t, 12.2, 17.0))
    text_block(d, t, 17.2, 27.2, "05  BLOCK", "Broadcast\nafter a block.", "The explorer draws the block\nin order, square by square.", counter(t, 17.6, 8.8))
    text_block(d, t, 27.4, LEN + 1, "SHRINCSnet", "The sphinx,\nin a Bitcoin block.", "", finale)
    return img


def main(out):
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                           "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", "18",
                           "-pix_fmt", "yuv420p", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    total = int(LEN * FPS)
    for i in range(total):
        ff.stdin.write(frame(i / FPS).tobytes())
        if i % 60 == 0:
            print(f"{i}/{total}", flush=True)
    ff.stdin.close()
    ff.wait()
    print(out)


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--still":
        for s in sys.argv[2:]:
            frame(float(s)).save(os.path.join(HERE, f"still_{s}.png"))
    else:
        main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "sphincs-demo.mp4"))
