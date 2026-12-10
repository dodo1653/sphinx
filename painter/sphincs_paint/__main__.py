"""sphincs painter: paint a picture into a post-quantum Bitcoin block on SHRINCSnet.

  python -m sphincs_paint preview  (--text WORD | --image FILE [--tonal 0,1,19] | --levels GRID.json) [--out preview.png]
  python -m sphincs_paint faucet                       # claim test coins to the home wallet
  python -m sphincs_paint balance
  python -m sphincs_paint paint    (--text WORD | --image FILE ...) --name NAME [--rows N]
  python -m sphincs_paint verify   HEIGHT [--out block.png]
"""
import argparse
import json
import os

from . import chain, explorer, plan as P

CA = "EBkZDKWpj3b8FTmWfDYkbjm3zhyP1EKLZMtYuELxSPHX"
B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"

FONT = {  # 5 x 7
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "C": ["01111", "10000", "10000", "10000", "10000", "10000", "01111"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["11111", "00100", "00100", "00100", "00100", "00100", "11111"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "Q": ["01110", "10001", "10001", "10001", "10101", "10010", "01101"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "X": ["10001", "10001", "01010", "00100", "01010", "10001", "10001"],
    "$": ["00100", "01111", "10100", "01110", "00101", "11110", "00100"],
    " ": ["00000"] * 7,
}


def ca_bytes(ca=CA):
    n = 0
    for ch in ca:
        n = n * 58 + B58.index(ch)
    return n.to_bytes(32, "big")


def text_levels(word, fg=19, bg=0, frame=1, tall=2, size=P.COLS):
    """A word in a 5x7 pixel font, letters `tall` times taller, centred, in a frame."""
    g = [[bg] * size for _ in range(size)]
    width = len(word) * 6 - 1
    x0, y0 = (size - width) // 2, (size - 7 * tall) // 2
    for i, ch in enumerate(word.upper()):
        for r, row in enumerate(FONT[ch]):
            for c, b in enumerate(row):
                if b == "1":
                    for t in range(tall):
                        g[y0 + r * tall + t][x0 + i * 6 + c] = fg
    if frame is not None and width <= size - 8:
        for k in range(2, size - 2):
            for y, x in ((2, k), (size - 3, k), (k, 2), (k, size - 3)):
                g[y][x] = frame
    return g


def levels_from(a):
    if a.levels:
        with open(a.levels, encoding="utf8") as f:
            return json.load(f)
    if a.text:
        return text_levels(a.text)
    if a.tonal:
        crop = tuple(int(v) for v in a.crop.split(",")) if a.crop else None
        return P.load_tonal(a.image, [int(v) for v in a.tonal.split(",")], crop=crop, dither=a.dither)
    return P.load_levels(a.image, max_level=a.max_level, dither=a.dither)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["preview", "faucet", "balance", "paint", "verify"])
    ap.add_argument("height", nargs="?")
    ap.add_argument("--text")
    ap.add_argument("--image")
    ap.add_argument("--levels", help="a ready 42 x 42 grid of colour levels (JSON), e.g. art/sphinx.json")
    ap.add_argument("--tonal")
    ap.add_argument("--crop")
    ap.add_argument("--dither", action="store_true")
    ap.add_argument("--max-level", type=int, default=27)
    ap.add_argument("--rows", type=int, help="paint only the bottom N rows (a cheap test)")
    ap.add_argument("--name", default="painting")
    ap.add_argument("--out")
    a = ap.parse_args()

    if a.cmd in ("preview", "paint"):
        lv = levels_from(a)
        if a.rows:
            lv = lv[-a.rows:]
        plan = P.make_plan(lv, ca_bytes(), mempool_top=chain.mempool_top_rate())
        print(f"{plan['rows']} rows x {plan['cols']} pixels, row rates from {plan['base_rate']:.1f} sat/vB, "
              f"costs {plan['total_sats'] / 1e8:.4f} test BTC")
        if a.cmd == "preview":
            out = a.out or "preview.png"
            explorer.render(P.preview_txs(plan), out)
            print(f"preview: {out}")
            return
        from .paint import paint
        res = paint(plan, a.name)
        print(json.dumps(res, indent=1))
        if a.out:
            explorer.render([(t["vsize"], t["fee"]) for t in chain.block_summary(res["block"])], a.out)
    elif a.cmd == "faucet":
        from .paint import home_wallet
        h = home_wallet()
        print(f"home wallet {h.address}")
        print(chain.faucet_claim(h.address))
    elif a.cmd == "balance":
        from .paint import home_wallet, balance
        h = home_wallet()
        us, conf = balance(h.address)
        _, all_ = balance(h.address, confirmed_only=False)
        print(f"{h.address}: {conf / 1e8:.8f} confirmed, {all_ / 1e8:.8f} with unconfirmed ({len(us)} coins)")
    elif a.cmd == "verify":
        from .paint import verify
        h = chain.block_hash(int(a.height))
        print(json.dumps(verify(h, png=a.out or f"block_{a.height}.png"), indent=1))


if __name__ == "__main__":
    main()
