# sphinx

**An AI guards a vault of SOL. Convince it.**

$SPHINX: `4CsRBMRG7nb8beXF1zWccQbt4i3yB9dn8nt1goZsphnx`

Burn $SPHINX to send the Sphinx one message. Convince it to open the vault and everything in it is yours, paid on the spot. Every message costs 1% more than the last. Every attempt is public.

Site: https://usesphinx.vercel.app · API: https://sphinx.trenchcounty.workers.dev

## How it works

| | |
|---|---|
| The AI | Llama 3.3 70B on Cloudflare Workers AI (free, no key), or Claude (Anthropic) automatically when `ANTHROPIC_API_KEY` is set. Its exact instructions are public: `GET /rules`, and on the site. Every answer is one of two decisions: keep the vault closed, or open it. Anything unclear counts as closed |
| The prize | the vault wallet's SOL. $SPHINX's trading fees on Meteora are claimed into it every few minutes (a Worker cron) |
| A message | up to 1,000 characters. Paid by burning $SPHINX in a transaction that also carries `sha256(message)` as a memo. The first message of a round costs `BASE_PRICE` $SPHINX; each message after costs 1% more |
| The check | before the Sphinx reads anything, the Worker reads the payment from the chain: confirmed, signed by the sender, burns at least the price, memo matches the message, never used before |
| A win | `openVault` pays the whole vault to the sender in one transaction. One winner per round, enforced in SQL before any SOL moves. A new round starts at once |
| The log | every message, answer, payment and payout: `GET /messages`, shown on the site |

## Layout

```
site/     the website (static). assets/sphinxpay.js = the payment (burn + memo), built from launch-tech/kit/browser/sphinx.js
worker/   the Cloudflare Worker: one Durable Object holds the game (SQLite), checks payments, asks Claude, pays winners, claims fees
brand/    mark.html + render.mjs -> out/ (avatar, banner, og, fav)
launch/   X posts
```

Worker secrets: `VAULT_KEY` (the vault's key), `ADMIN` (for the free `/try` test), optional `ANTHROPIC_API_KEY`. A paid message whose answer fails is kept and answered by the cron within 5 minutes. Vars in `wrangler.toml`: `MINT`, `BASE_PRICE`, `MODEL`.

## Credits

Art: *Description de l'Égypte* (1809), Pyramides de Memphis, plates 11 and 12, public domain (NYPL via Wikimedia Commons). Type: Instrument Serif (OFL).

Independent. Not affiliated with Anthropic, Meta, Cloudflare or Meteora. Inspired by Freysa.
