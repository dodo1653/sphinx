"""SHRINCSnet over its public Esplora/mempool REST API and its proof-of-work faucet."""
import hashlib
import json
import time
import urllib.error
import urllib.request

API = "https://mempool.shrincsnet.com/api"
FAUCET = "https://faucet.shrincsnet.com"
UA = {"User-Agent": "sphincs-painter/1.0"}


def _req(url, data=None, ctype=None, tries=4):
    for attempt in range(tries):
        try:
            headers = dict(UA)
            if ctype:
                headers["Content-Type"] = ctype
            r = urllib.request.Request(url, data=data, headers=headers, method="POST" if data is not None else "GET")
            with urllib.request.urlopen(r, timeout=30) as resp:
                return resp.read().decode()
        except urllib.error.HTTPError as e:
            body = e.read().decode(errors="replace")
            if e.code in (429, 502, 503, 504) and attempt < tries - 1:
                time.sleep(1.5 * (attempt + 1))
                continue
            raise RuntimeError(f"{e.code} {url}: {body[:300]}") from None
        except (urllib.error.URLError, TimeoutError):
            if attempt == tries - 1:
                raise
            time.sleep(1.5 * (attempt + 1))


def get(path):
    out = _req(API + path)
    try:
        return json.loads(out)
    except json.JSONDecodeError:
        return out


def tip():
    return int(get("/blocks/tip/height"))


def utxos(address):
    return get(f"/address/{address}/utxo")


def broadcast(tx_hex):
    return _req(API + "/tx", data=tx_hex.encode(), ctype="text/plain").strip()


def tx_status(txid):
    return get(f"/tx/{txid}/status")


def block_summary(block_hash):
    return get(f"/v1/block/{block_hash}/summary")


def block_hash(height):
    return get(f"/block-height/{height}")


def mempool_top_rate():
    """The highest fee rate waiting in the mempool's next projected blocks."""
    blocks = get("/v1/fees/mempool-blocks")
    return max((max(b["feeRange"]) for b in blocks if b.get("feeRange")), default=1.0)


def wait_for_block(after_height, poll=5, timeout=1800):
    t0 = time.time()
    while time.time() - t0 < timeout:
        h = tip()
        if h > after_height:
            return h
        time.sleep(poll)
    raise TimeoutError("no new block")


def faucet_claim(address, sats=100_000_000):
    """Claim test coins: solve the faucet's proof of work (sha256(challenge:nonce) with `bits` leading zero bits)."""
    ch = json.loads(_req(FAUCET + "/api/challenge"))
    challenge, bits = ch["challenge"], int(ch["bits"])
    n = 0
    while True:
        h = int.from_bytes(hashlib.sha256(f"{challenge}:{n}".encode()).digest(), "big")
        if h >> (256 - bits) == 0:
            break
        n += 1
    body = json.dumps({"address": address, "sats": sats, "challenge": challenge, "nonce": str(n)}).encode()
    return json.loads(_req(FAUCET + "/api/claim", data=body, ctype="application/json"))
