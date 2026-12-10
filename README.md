<p align="center"><img src="proof/sphinx-block.png" width="560" alt="A SHRINCSnet block that draws the word SPHINX"></p>

<h1 align="center">SPHINX</h1>

<p align="center"><b>Paint any picture into a post-quantum Bitcoin block.</b><br>
Every pixel is its own transaction, signed with a SHRINCS key.</p>

<p align="center">
<a href="https://x.com/SPHINCSBTC">X @SPHINCSBTC</a> ·
<a href="docs/block-art.md">How it works</a> ·
<a href="#proof">Proof on chain</a> ·
<a href="#run-it">Run it</a>
</p>

<p align="center"><code>$SPHINX · 6FoA6ULFxht7pGXSKToVDzzQygZ1xsx8BNU8DkDSPHNX</code><br>Paired with WBTC</p>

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

**SPHINX is the tool for that last part, done properly.**

## What SPHINX does

Give it a picture or a word. SPHINX:

1. fits it to **42 × 42 pixels**, in the explorer's own colours
2. makes one P2MR wallet per row (a SHRINCS key and a P-521 key)
3. funds every row from the SHRINCSnet faucet in one transaction
4. signs every pixel with a **stateful SHRINCS signature**, each pixel its own transaction
5. broadcasts the whole picture right after a block, so it gets a block to itself
6. checks the mined block against the plan, square for square

Every pixel also carries the **$SPHINX CA** in its OP_RETURN, so the coin is written into the block about 1,764 times.

### Why 42 × 42 and not 21 × 21

Every block picture so far is 21 × 21. That isn't a style choice. It's a layout bug.

Draw rows of 2-unit squares and each row leaves a 2-unit gap at the right edge. The next row's first square falls into it, and the whole picture shears. The safe way out is fat 4 × 4 squares, which only fit 21 to a row.

SPHINX closes every row's gap with tiny 1 × 1 post-quantum transactions placed exactly where the explorer puts them. The result is four times the pixels on the same canvas. [The full write-up](docs/block-art.md) covers how the explorer lays out a block, the colour table, and why each row is one cluster.

## Proof

<a name="proof"></a>

The picture at the top is the SPHINX block as the explorer will draw it. It was rendered by `explorer.py` from the exact transactions the painter signs: 42 rows, 1,764 pixels, plus fillers and children, 1,889 transactions in all.

The painter was run live on SHRINCSnet. Its funding transaction was accepted by the network with a SHRINCS signature: [`44859ba2…4018215`](https://mempool.shrincsnet.com/tx/44859ba2b0e100944eea20147950157e2cac2fc9f1969d159ec383adf4018215). Painted blocks are listed here as they land:

| Block | Picture | Transactions |
|---|---|---|
| *painting now* | SPHINX wordmark, 42 × 42 | 1,889 |

## Run it

Needs Python 3.10+ and Pillow. Everything else is in `painter/vendor`. No node is needed: SPHINX talks to SHRINCSnet's public API.

```bash
cd painter
pip install pillow

# see what a picture becomes, and what it costs in test coins
python -m sphinx_paint preview --text SPHINX
python -m sphinx_paint preview --image your-logo.png

# claim test coins from the SHRINCSnet faucet (proof of work, solved for you)
python -m sphinx_paint faucet

# paint it (try --rows 3 first: three rows, almost free)
python -m sphinx_paint paint --image your-logo.png --name mine

# redraw any block the way the explorer does
python -m sphinx_paint verify 791 --out block_791.png
```

| File | What it does |
|---|---|
| `painter/sphinx_paint/explorer.py` | The explorer's layout and colours, reproduced exactly |
| `painter/sphinx_paint/plan.py` | Picture to rows: pixel fees, fillers, row rates, child fees |
| `painter/sphinx_paint/wallet.py` | P2MR wallets: SHRINCS + P-521 leaves, durable signing counters |
| `painter/sphinx_paint/paint.py` | Fund, sign in parallel, broadcast after a block, verify |
| `painter/sphinx_paint/chain.py` | SHRINCSnet REST API and the faucet's proof of work |

## $SPHINX

- **CA:** `6FoA6ULFxht7pGXSKToVDzzQygZ1xsx8BNU8DkDSPHNX`
- **Pair:** WBTC
- **X:** [@SPHINCSBTC](https://x.com/SPHINCSBTC)

## Credits

- **SHRINCS:** Jonas Nick and Mikhail Kudinov, Blockstream Research. [Draft BIP](https://github.com/SHRINCS/shrincs-bip).
- **The cryptography upgrade proposal:** [Delving Bitcoin](https://delvingbitcoin.org/t/design-for-a-bitcoin-cryptography-upgrade/3338).
- **SHRINCSnet** and its explorer, faucet and API: [@PortlandHODL](https://x.com/PortlandHODL), [shrincsnet.com](https://shrincsnet.com).
- **Vendored code:** the SHRINCS, P-521 and P2MR signers in `painter/vendor` come from [shrincsnet/bitcoin-dev](https://github.com/shrincsnet/bitcoin-dev) (Bitcoin Core's test framework, MIT).

SPHINX is independent. It is not affiliated with any of the people or projects above. SHRINCSnet is a test network: its coins have no value, and it is reset from time to time.

## License

MIT
