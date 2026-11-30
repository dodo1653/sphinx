// $SPHINX's trading fees into the vault: when the vault launched $SPHINX (creator) or is named as its fee claimer (partner) on
// Meteora's Dynamic Bonding Curve, it can claim the SOL fees itself. Uses Meteora's own SDK.
import { Connection, PublicKey } from '@solana/web3.js'
import * as M from '@meteora-ag/dynamic-bonding-curve-sdk'
import BN from 'bn.js'

export async function claimFees(env, vault) {
  const c = new Connection(env.RPC || 'https://solana-rpc.publicnode.com', 'confirmed'), d = new M.DynamicBondingCurveClient(c, 'confirmed')
  const disc = new M.DynamicBondingCurveClient(new Connection('https://api.mainnet-beta.solana.com', 'confirmed'), 'confirmed')
  const pool = env.POOL ? { publicKey: new PublicKey(env.POOL) } : await disc.state.getPoolByBaseMint(new PublicKey(env.MINT))
  if (!pool) return { error: 'no Meteora pool for $SPHINX' }
  const g = await d.state.getPool(pool.publicKey), ps = g?.poolState || g, cfg = await d.state.getPoolConfig(ps.config)
  const max = new BN('18446744073709551615'), me = vault.publicKey, out = []
  const go = async (tx, label) => { const { blockhash } = await c.getLatestBlockhash(); tx.feePayer = me; tx.recentBlockhash = blockhash; tx.sign(vault); out.push(label + ' ' + (await c.sendRawTransaction(tx.serialize(), { maxRetries: 3 }))) }
  if (ps.creator.equals(me) && BigInt(ps.creatorQuoteFee.toString()) > 1_000_000n) await go(await d.creator.claimCreatorTradingFee({ creator: me, payer: me, pool: pool.publicKey, maxBaseAmount: max, maxQuoteAmount: max }), 'creator')
  if (cfg.feeClaimer.equals(me) && BigInt(ps.partnerQuoteFee.toString()) > 1_000_000n) await go(await d.partner.claimPartnerTradingFee({ feeClaimer: me, payer: me, pool: pool.publicKey, maxBaseAmount: max, maxQuoteAmount: max }), 'partner')
  return { claimed: out }
}
