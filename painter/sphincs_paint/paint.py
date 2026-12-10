"""Fund, sign and broadcast a picture, then check the block it lands in."""
import json
import os
import time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor

from . import chain, explorer
from .plan import KEEP, preview_txs
from .wallet import PIXEL_DEPTH, Wallet, dummy_witness, new_tx, op_return, vsize
from test_framework.messages import CTxOut

HOME_DEPTH = 10   # 1,024 stateful signatures for the wallet that holds the test coins
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
STATE = os.path.join(ROOT, ".state")


def _state_file(path, seed):
    if not os.path.exists(path):
        with open(path, "w", encoding="utf8") as f:
            json.dump({"counters": {seed.hex(): 0}}, f)
    with open(path, encoding="utf8") as f:
        return json.load(f)["counters"].get(seed.hex(), 0)


def home_wallet():
    """The wallet that receives faucet coins and funds every painting (seed kept in .state, never printed)."""
    os.makedirs(STATE, exist_ok=True)
    seed_path = os.path.join(STATE, "home.seed")
    if not os.path.exists(seed_path):
        with open(seed_path, "w", encoding="utf8") as f:
            f.write(os.urandom(32).hex())
    seed = bytes.fromhex(open(seed_path, encoding="utf8").read().strip())
    state = os.path.join(STATE, "home.json")
    return Wallet(seed, depth=HOME_DEPTH, counter=_state_file(state, seed), state_path=state)


def balance(address, confirmed_only=True):
    us = chain.utxos(address)
    if confirmed_only:
        us = [u for u in us if u["status"]["confirmed"]]
    return us, sum(u["value"] for u in us)


def fund_rows(home, rows, plan, fee_rate=3.0):
    """One transaction from the home wallet to every row wallet, change back home."""
    us, have = balance(home.address)
    need = plan["total_sats"]
    outs = [(c["fund"], r.spk) for c, r in zip(plan["chains"], rows)]
    lf = home.tree.leaves["pqc"]
    sig_len = 629 + 16 * (HOME_DEPTH - PIXEL_DEPTH)  # a deeper balanced tree adds one 16-byte node per level
    picked, total = [], 0
    for u in sorted(us, key=lambda u: -u["value"]):
        picked.append(u)
        total += u["value"]
        tx = new_tx([(u["txid"], u["vout"]) for u in picked], outs + [(1, home.spk)])
        dummy_witness(tx, sig_len, len(bytes(lf.script)), 1 + len(lf.merklebranch))
        fee = int(vsize(tx) * fee_rate) + 50
        if total >= need + fee + 1000:
            break
    else:
        raise RuntimeError(f"home wallet has {have} sats confirmed, needs {need} + fees: claim from the faucet first")
    tx = new_tx([(u["txid"], u["vout"]) for u in picked], outs + [(total - need - fee, home.spk)])
    spent = [CTxOut(u["value"], home.spk) for u in picked]
    for i in range(len(picked)):
        home.sign_input(tx, i, spent, "pqc")
    txid = chain.broadcast(tx.serialize().hex())
    assert txid == tx.txid_hex, (txid, tx.txid_hex)
    return txid


def build_chain(job):
    """Runs in a worker process: sign one row's chain. Returns [(txid, hex)]."""
    seed = bytes.fromhex(job["seed"])
    w = Wallet(seed, depth=PIXEL_DEPTH, counter=_state_file(job["state"], seed), state_path=job["state"])
    data = bytes.fromhex(job["data"])
    home_spk = bytes.fromhex(job["home_spk"])
    prev_txid, prev_n, value = job["funding"]
    out = []
    for v_expected, fee, kind in job["txs"]:
        new_value = value - fee
        outputs = [(new_value, w.spk)] + ([(0, op_return(data))] if kind == "pixel" else [])
        tx = new_tx([(prev_txid, prev_n)], outputs)
        w.sign_input(tx, 0, [CTxOut(value, w.spk)], "pqc")
        assert abs(vsize(tx) - v_expected) < 0.01, (kind, vsize(tx), v_expected)
        out.append((tx.txid_hex, tx.serialize().hex()))
        prev_txid, prev_n, value = tx.txid_hex, 0, new_value
    child = new_tx([(prev_txid, prev_n)], [(value - job["child_fee"], home_spk)])
    w.sign_input(child, 0, [CTxOut(value, w.spk)], "ecc")
    assert abs(vsize(child) - job["child_vsize"]) < 0.01
    assert value - job["child_fee"] == KEEP
    out.append((child.txid_hex, child.serialize().hex()))
    return out


def paint(plan, name, log=print, workers=None):
    jobdir = os.path.join(STATE, "jobs", name)
    os.makedirs(jobdir, exist_ok=True)
    home = home_wallet()
    log(f"home wallet {home.address}")
    rows = []
    seeds = []
    for i in range(plan["rows"]):
        seed = os.urandom(32)
        seeds.append(seed.hex())
    with open(os.path.join(jobdir, "seeds.json"), "w", encoding="utf8") as f:
        json.dump(seeds, f)
    log(f"making {plan['rows']} row wallets")
    with ProcessPoolExecutor(max_workers=workers) as ex:
        addrs = list(ex.map(_row_address, seeds))
    for s, (addr, spk) in zip(seeds, addrs):
        rows.append(type("Row", (), {"address": addr, "spk": bytes.fromhex(spk)}))
    log(f"funding them: {plan['total_sats'] / 1e8:.4f} sBTC")
    fund_txid = fund_rows(home, rows, plan)
    log(f"funding tx {fund_txid}, waiting for it to confirm")
    while not chain.tx_status(fund_txid).get("confirmed"):
        time.sleep(8)
    jobs = []
    for i, (c, seed) in enumerate(zip(plan["chains"], seeds)):
        jobs.append({"seed": seed, "state": os.path.join(jobdir, f"row{i:02d}.json"), "data": plan["data"],
                     "home_spk": home.spk.hex(), "funding": (fund_txid, i, c["fund"]),
                     "txs": [tuple(t) for t in c["txs"]], "child_fee": c["child_fee"], "child_vsize": plan["child_vsize"]})
    log("signing every pixel with its SHRINCS key")
    t0 = time.time()
    with ProcessPoolExecutor(max_workers=workers) as ex:
        signed = list(ex.map(build_chain, jobs))
    n = sum(len(s) for s in signed)
    log(f"signed {n} transactions in {time.time() - t0:.0f}s")
    with open(os.path.join(jobdir, "txs.json"), "w", encoding="utf8") as f:
        json.dump(signed, f)
    top = chain.mempool_top_rate()
    if top >= plan["base_rate"]:
        raise RuntimeError(f"mempool now pays {top} sat/vB, above the plan's {plan['base_rate']:.1f}: rebuild")
    h = chain.tip()
    log(f"waiting for block {h + 1} so the picture has a whole block interval to itself")
    h = chain.wait_for_block(h, poll=2)
    t0 = time.time()

    def send(txid, hx):
        # the API sits on several nodes: a child can reach one before its parent has
        # propagated there (-25, missing inputs), so retry briefly
        for _ in range(60):
            try:
                got = chain.broadcast(hx)
            except RuntimeError as e:
                m = str(e)
                if "-27" in m or "already" in m:
                    return
                if "-25" in m:
                    time.sleep(0.4)
                    continue
                raise
            if got != txid:
                raise RuntimeError(f"broadcast returned {got} for {txid}")
            return
        raise RuntimeError(f"{txid}: parent never arrived")

    def send_row(rowtxs):
        for txid, hx in rowtxs:
            send(txid, hx)
        return len(rowtxs)

    with ThreadPoolExecutor(max_workers=len(signed)) as ex:
        sent = sum(ex.map(send_row, signed))
    log(f"broadcast {sent} transactions in {time.time() - t0:.0f}s after block {h}; waiting for the next block")
    first = signed[0][0][0]
    while not chain.tx_status(first).get("confirmed"):
        time.sleep(5)
    st = chain.tx_status(first)
    result = verify(st["block_hash"], signed)
    result.update(height=st["block_height"], block=st["block_hash"], fund_txid=fund_txid)
    with open(os.path.join(jobdir, "result.json"), "w", encoding="utf8") as f:
        json.dump(result, f, indent=1)
    return result


def _row_address(seed_hex):
    w = Wallet(bytes.fromhex(seed_hex), depth=PIXEL_DEPTH)
    return w.address, w.spk.hex()


def verify(block_hash, signed=None, png=None):
    """Fetch a block's summary, render it as the explorer does, and check our transactions are in it, in order."""
    summary = chain.block_summary(block_hash)
    order = [t["txid"] for t in summary]
    res = {"txs_in_block": len(order)}
    if signed:
        ours = [txid for row in signed for txid, _ in row]
        pos = {t: i for i, t in enumerate(order)}
        missing = [t for t in ours if t not in pos]
        idx = [pos[t] for t in ours if t in pos]
        res.update(ours=len(ours), missing=len(missing), in_order=idx == sorted(idx) and idx == list(range(idx[0], idx[0] + len(idx))) if idx else False)
    if png:
        explorer.render([(t["vsize"], t["fee"]) for t in summary], png)
        res["png"] = png
    return res
