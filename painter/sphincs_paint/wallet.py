"""P2MR wallets with a SHRINCS key (post-quantum leaf) and a P-521 key (ECC leaf).

Every pixel is spent through the PQC leaf with a stateful SHRINCS signature. The signing
state (how many stateful signatures a key has made) is written to disk BEFORE each
signature, so a key never signs twice with the same leaf, even after a crash."""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "vendor"))

from test_framework.crypto import p521  # noqa: E402
from test_framework.messages import COutPoint, CTransaction, CTxIn, CTxInWitness, CTxOut  # noqa: E402
from test_framework.p2mr import (  # noqa: E402
    KEY_TYPE_SHRINCS, LEAF_VERSION_ECC, LEAF_VERSION_PQC, ShrincsKey,
    p2mr_construct, p2mr_control_block, p2mr_sighash, pqc_shrincs_pubkey, sign_ecc, sign_pqc_shrincs,
)
from test_framework.script import CScript, OP_CHECKSIG, OP_RETURN, SIGHASH_ALL  # noqa: E402
from test_framework.segwit_addr import decode_segwit_address, encode_segwit_address  # noqa: E402

HRP = "tb"
# A balanced SHRINCS tree of depth d has 2^d stateful signatures, all the same size:
# depth 6 -> 64 signatures of 628 bytes, which keeps every pixel transaction one size.
PIXEL_DEPTH = 6


class Wallet:
    def __init__(self, seed: bytes, depth=PIXEL_DEPTH, counter=0, state_path=None):
        self.seed = seed
        self.depth = depth
        self.shrincs = ShrincsKey(seed + b"/shrincs", balanced=True, depth=depth)
        self.shrincs.counter = counter
        self.p521_sec, self.p521_pub = p521.generate_key(seed + b"/p521")
        self.tree = p2mr_construct([
            ("pqc", CScript([pqc_shrincs_pubkey(self.shrincs), OP_CHECKSIG]), LEAF_VERSION_PQC),
            ("ecc", CScript([self.p521_pub, OP_CHECKSIG]), LEAF_VERSION_ECC),
        ])
        self.spk = bytes(self.tree.scriptPubKey)
        self.address = encode_segwit_address(HRP, 2, self.tree.merkle_root)
        self.state_path = state_path

    @property
    def capacity(self):
        return (1 << self.depth) - self.shrincs.counter

    def _save_counter(self, value):
        if not self.state_path:
            return
        with open(self.state_path, encoding="utf8") as f:
            state = json.load(f)
        state["counters"][self.seed.hex()] = value
        tmp = self.state_path + ".tmp"
        with open(tmp, "w", encoding="utf8") as f:
            json.dump(state, f)
        os.replace(tmp, self.state_path)

    def sign_input(self, tx, i, spent, leaf="pqc"):
        """Sign input i (spending the CTxOuts in `spent`) through a leaf and set its witness."""
        lf = self.tree.leaves[leaf]
        if leaf == "pqc":
            if self.capacity <= 0:
                raise RuntimeError("SHRINCS key is out of stateful signatures")
            self._save_counter(self.shrincs.counter + 1)  # record first, then sign
            sig = sign_pqc_shrincs(self.shrincs, p2mr_sighash(tx, spent, SIGHASH_ALL, i, lf, key_version=KEY_TYPE_SHRINCS), SIGHASH_ALL)
        else:
            sig = sign_ecc(self.p521_sec, p2mr_sighash(tx, spent, SIGHASH_ALL, i, lf, key_version=0), SIGHASH_ALL)
        while len(tx.wit.vtxinwit) < len(tx.vin):
            tx.wit.vtxinwit.append(CTxInWitness())
        tx.wit.vtxinwit[i].scriptWitness.stack = [sig, bytes(lf.script), p2mr_control_block(lf)]
        return tx


def spk_of(address):
    ver, prog = decode_segwit_address(HRP, address)
    if ver is None:
        raise ValueError(f"not a {HRP} address: {address}")
    return bytes([0x50 + ver if ver else 0, len(prog)]) + bytes(prog)


def new_tx(inputs, outputs):
    """inputs: [(txid_hex, vout)], outputs: [(value, script_bytes)]"""
    tx = CTransaction()
    tx.version = 2
    tx.vin = [CTxIn(COutPoint(int(t, 16), n), nSequence=0xfffffffd) for t, n in inputs]
    tx.vout = [CTxOut(v, s) for v, s in outputs]
    return tx


def op_return(data: bytes):
    return bytes(CScript([OP_RETURN, data]))


def vsize(tx):
    """weight / 4, as the explorer reports it (fractional)."""
    return tx.get_weight() / 4


def dummy_witness(tx, sig_len, leaf_script_len, control_len):
    """Fill every input with a witness of the final size, to measure a transaction before signing."""
    tx.wit.vtxinwit = [CTxInWitness() for _ in tx.vin]
    for w in tx.wit.vtxinwit:
        w.scriptWitness.stack = [b"\0" * sig_len, b"\0" * leaf_script_len, b"\0" * control_len]
    return tx
