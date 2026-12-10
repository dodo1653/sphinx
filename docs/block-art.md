# How a picture gets into a Bitcoin block

A block explorer draws a block as a field of squares, one per transaction. Block art is a block whose transactions were built so that this field shows a picture. This page explains exactly how the explorer SHRINCSnet runs (mempool v3.3.2) turns a block into squares, and how SPHINCS builds a block that turns into the picture it wants.

Everything here was checked against the live explorer: `painter/sphincs_paint/explorer.py` redraws real SHRINCSnet blocks square for square.

## 1. What the explorer draws

The block page lays transactions on a grid **86 units wide**, in the block's own order, coinbase first. There is no sorting.

**Size.** Each transaction is a square whose side comes from its virtual size:

```
vbytes_per_unit = 1,000,000 / (86 / 1.02)^2 = 140.671
side = clamp(round(sqrt(1.1 * vsize / vbytes_per_unit)), 1, 86)
```

| side | vsize |
|---|---|
| 1 unit | under 287.7 vB |
| 2 units | 287.7 to 799.1 vB |
| 3 units | 799.1 to 1,566.3 vB |
| 4 units | 1,566.3 to 2,589.2 vB |

**Place.** First fit: for each transaction in order, the lowest row that has room, then the leftmost x in that row where the whole square is free. Row 0 is the bottom of the canvas and rows grow upward.

**Colour.** The transaction's own fee rate, `fee / vsize`, looked up in fixed levels with no blending:

| sat/vB | 0 | 1 | 2 | ... | 20 | 30 | 50 | 100 | 200 | 500 | 1000 | 2000+ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| colour | `#007d3d` | `#557d00` | `#5d7d01` | ... | `#a67d0e` | `#aa7d0f` | `#bb7d11` | `#be6820` | `#bc4f30` | `#ba3243` | `#b61951` | `#ae005b` |

There are 39 levels in all: a dark green, then olive, gold, orange and red, up to magenta. The full table is in `explorer.py`. A colour is chosen by paying the fee rate inside its band.

## 2. The problem: position and colour are tied together

Position comes from block order. Colour comes from fee rate. But a miner fills a block in fee-rate order, so a naive set of transactions arrives sorted by colour: a gradient, not a picture.

## 3. The way round it: one cluster per row

Bitcoin Core (v32, cluster mempool) builds a block **chunk by chunk, in descending chunk fee rate**. Inside a chunk, a chain stays in chain order. So each image row is built as one chain:

```
funding ─▶ pixel 1 ─▶ pixel 2 ─▶ … ─▶ pixel 42 ─▶ filler ×3 ─▶ child
```

- Every **pixel** spends the previous one's change and pays exactly its colour's fee rate. Each pixel is a P2MR spend through the post-quantum leaf, signed with a **stateful SHRINCS signature** (628 bytes), with a 32-byte OP_RETURN. That is 317.25 vB, a 2×2 square.
- The **child** spends the last output through the small P-521 leaf (154 vB, 1×1). It pays enough that the whole chain is **one chunk** at the row's rate R.
- A chain is one chunk only if no prefix of it pays more per vbyte than the whole. R is therefore set above every row's best prefix rate. R also has to beat anything else waiting in the mempool, or someone else's transactions land first.

Rows get slightly different rates (R, R − 0.05, R − 0.1, …), so they come out in a fixed order: the first chain is the bottom row of the picture, and its pixels run left to right.

## 4. The gutter fix (why other paintings are 21 wide)

42 squares of 2 units fill 84 of the 86 units, which leaves a 2×2 gap at the end of every band. The next row's first square fits exactly into that gap and shifts every row after it by one square. The picture shears diagonally. The safe workaround is fat 4×4 squares, 21 per row. That is why the block art so far is 21×21.

SPHINCS closes each band itself. After its 42 pixels, every chain adds **1×1 fillers**: post-quantum spends without the OP_RETURN (274 vB, under the 287.7 vB line). With the child that makes four 1×1 cells, or three in the bottom band, where the coinbase already takes one. The explorer places 1×1 squares lowest row first, so they drop exactly into the gap. Every band is full before the next one starts, so **42×42 pixels fill the whole 86×86 canvas, four times the pixels of a 21×21 block.**

## 5. What a painting costs

All amounts are test coins from the public SHRINCSnet faucet.

- **Pixels:** each pays its colour (for example dark green at 0.5 sat/vB, or orange at about 110 sat/vB).
- **Children:** each row's child tops the row up to R.
- **Funding:** one transaction funds all 42 row wallets, and each row's leftover (1,000 sat) goes back home.
- **Total:** the SPHINCS wordmark costs about 0.44 test BTC, under half of one faucet claim.

## 6. Keys

Each row has its own P2MR wallet with two leaves:

- **PQC leaf:** a balanced SHRINCS key of depth 6, which gives 64 stateful signatures, all the same size.
- **ECC leaf:** a P-521 key.

A row uses 45 of its 64 SHRINCS signatures. The signing counter is written to disk **before** every signature, so a key can never reuse a one-time leaf, even after a crash. The signers are the reference ones from SHRINCSnet's own Bitcoin Core branch (`painter/vendor`, MIT).
