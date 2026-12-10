<p align="center"><img src="brand/out/qbanner.png" width="900" alt="The Sphinx of Giza dissolving into a SHRINCSnet block"></p>

<h1 align="center">SPHINCS</h1>

<p align="center"><b>Paint any picture into a post-quantum Bitcoin block.</b><br>
Every pixel is its own transaction, signed with a SHRINCS key.</p>

<p align="center">
<a href="https://x.com/SPHINCSBTC">X @SPHINCSBTC</a> ·
<a href="docs/block-art.md">How it works</a> ·
<a href="film/sphincs-demo.mp4">Watch it (32 s)</a> ·
<a href="#proof">Proof on chain</a> ·
<a href="#run-it">Run it</a>
</p>

<p align="center"><code>$SPHINCS · EBkZDKWpj3b8FTmWfDYkbjm3zhyP1EKLZMtYuELxSPHX</code><br>Paired with WBTC</p>

---

## Bitcoin is getting a post-quantum signature

In December 2026, ten Bitcoin developers published *A Design for a Bitcoin Cryptography Upgrade*. It proposes a new output type, **P2MR** (Pay-to-Merkle-Root), with two new signature checks:

- **SHRINCS**, a hash-based signature from Blockstream Research (Jonas Nick, Mikhail Kudinov).
- **P-521**, a classical curve. It sits behind a *Tripwire* that switches it off once it is broken.

**SHRINCS stands for _Shrunken SPHINCS_.** SPHINCS is the hash-based signature family that NIST standardised as SLH-DSA. Its security rests only on SHA-256, the hash Bitcoin already trusts. A quantum computer that breaks elliptic curves does not break it. SHRINCS shrinks SPHINCS for Bitcoin: a key signs a few hundred bytes at a time (statefully) instead of several kilobytes.

Then things moved fast:

- **SHRINCSnet** went live: a public Bitcoin signet running the proposal, built by [@PortlandHODL](https://x.com/PortlandHODL). It has an explorer, a faucet, a browser wallet and an MCP server.
- **Hardware wallets signed post-quantum transactions** within hours: a Ledger, a Foundation Passport Prime and a SeedSigner.
- **The first post-quantum Lightning channel** was opened over SHRINCS.
- **Blocks became canvases.** Someone built a whole block of post-quantum transactions whose fee rates make the explorer draw a picture. Quantum Pepe was born.

**This project carries that name, SPHINCS, and it is the tool for that last part, done properly.**

## What SPHINCS does

Give it a picture or a word. SPHINCS:

1. fits it to **42 × 42 pixels**, in the explorer's own colours
2. makes one P2MR wallet per row (a SHRINCS key and a P-521 key)
3. funds every row from the SHRINCSnet faucet in one transaction
4. signs every pixel with a **stateful SHRINCS signature**, each pixel its own transaction
5. broadcasts the whole picture right after a block, so it gets a block to itself
6. checks the mined block against the plan, square for square

Every pixel also carries the **$SPHINCS CA** in its OP_RETURN, so the coin is written into the block about 1,764 times.

### Why 42 × 42 and not 21 × 21

Every block picture so far is 21 × 21. That isn't a style choice. It's a layout bug.

Draw rows of 2-unit squares and each row leaves a 2-unit gap at the right edge. The next row's first square falls into it, and the whole picture shears. The safe way out is fat 4 × 4 squares, which only fit 21 to a row.

SPHINCS closes every row's gap with tiny 1 × 1 post-quantum transactions placed exactly where the explorer puts them. The result is four times the pixels on the same canvas. [The full write-up](docs/block-art.md) covers how the explorer lays out a block, the colour table, and why each row is one cluster.

## Watch it

[`film/sphincs-demo.mp4`](film/sphincs-demo.mp4), 32 seconds: the 1809 engraving of the Sphinx becomes 42 × 42 fee rates, each row becomes one transaction chain, every pixel is signed with SHRINCS, and the explorer draws the block square by square.

Every frame is drawn by the painter's own code: the same levels (`painter/art/sphinx.json`), plan, fee rates and explorer layout that `paint` uses. Rebuild it with `cd painter && python ../film/film.py`.

<p align="center"><img src="proof/sphinx-block-preview.png" width="440" alt="The sphinx block as the explorer will draw it"></p>

## Proof

<a name="proof"></a>

The sphinx above is the block as the explorer will draw it, rendered by `explorer.py` from the exact transactions the painter signs: 42 rows, 1,764 pixels, 125 fillers and 42 children, 1,931 transactions, 600,600 vB.

Live on SHRINCSnet:

| Block | What | Result |
|---|---|---|
| [806](https://mempool.shrincsnet.com/block/00000140242e0abe0f31b9bbd0ed276d0c759f86883c7b36c3afe8f5052862a4) | first run: the bottom 3 rows | 137 of 137 transactions in the block, in exactly the planned order |
| *next* | the Sphinx, 42 × 42 (`painter/art/sphinx.json`) | signed and broadcast in one block interval |

Every row wallet was funded in one transaction signed with a SHRINCS key: [`44859ba2…4018215`](https://mempool.shrincsnet.com/tx/44859ba2b0e100944eea20147950157e2cac2fc9f1969d159ec383adf4018215).

## Run it

Needs Python 3.10+ and Pillow. Everything else is in `painter/vendor`. No node is needed: SPHINCS talks to SHRINCSnet's public API.

```bash
cd painter
pip install pillow

# see what a picture becomes, and what it costs in test coins
python -m sphincs_paint preview --text SPHINCS
python -m sphincs_paint preview --image your-logo.png

# claim test coins from the SHRINCSnet faucet (proof of work, solved for you)
python -m sphincs_paint faucet

# paint it (try --rows 3 first: three rows, almost free)
python -m sphincs_paint paint --image your-logo.png --name mine

# or the sphinx itself
python -m sphincs_paint paint --levels art/sphinx.json --name sphinx

# redraw any block the way the explorer does
python -m sphincs_paint verify 791 --out block_791.png
```

| File | What it does |
|---|---|
| `painter/sphincs_paint/explorer.py` | The explorer's layout and colours, reproduced exactly |
| `painter/sphincs_paint/plan.py` | Picture to rows: pixel fees, fillers, row rates, child fees |
| `painter/sphincs_paint/wallet.py` | P2MR wallets: SHRINCS + P-521 leaves, durable signing counters |
| `painter/sphincs_paint/paint.py` | Fund, sign in parallel, broadcast after a block, verify |
| `painter/sphincs_paint/chain.py` | SHRINCSnet REST API and the faucet's proof of work |
| `painter/art/sphinx.json` | The Sphinx of Giza as 42 × 42 colour levels (from the 1809 engraving) |
| `film/film.py` | The demo film, drawn frame by frame from the painter's own plan and layout |

## $SPHINCS

- **CA:** `EBkZDKWpj3b8FTmWfDYkbjm3zhyP1EKLZMtYuELxSPHX`
- **Pair:** WBTC
- **X:** [@SPHINCSBTC](https://x.com/SPHINCSBTC)

## Credits

- **The sphinx:** *Description de l'Égypte* (1809), Pyramides de Memphis, plates 11 and 12, public domain.
- **SHRINCS:** Jonas Nick and Mikhail Kudinov, Blockstream Research. [Draft BIP](https://github.com/SHRINCS/shrincs-bip).
- **The cryptography upgrade proposal:** [Delving Bitcoin](https://delvingbitcoin.org/t/design-for-a-bitcoin-cryptography-upgrade/3338).
- **SHRINCSnet** and its explorer, faucet and API: [@PortlandHODL](https://x.com/PortlandHODL), [shrincsnet.com](https://shrincsnet.com).
- **Vendored code:** the SHRINCS, P-521 and P2MR signers in `painter/vendor` come from [shrincsnet/bitcoin-dev](https://github.com/shrincsnet/bitcoin-dev) (Bitcoin Core's test framework, MIT).

SPHINCS is independent. It is not affiliated with any of the people or projects above. SHRINCSnet is a test network: its coins have no value, and it is reset from time to time.

## License

MIT
